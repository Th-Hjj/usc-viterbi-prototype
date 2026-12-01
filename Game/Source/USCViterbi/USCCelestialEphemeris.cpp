#include "USCCelestialEphemeris.h"

namespace
{
	constexpr double Deg2Rad = UE_DOUBLE_PI / 180.0;
	constexpr double Rad2Deg = 180.0 / UE_DOUBLE_PI;
	constexpr double EarthRadiusKm = 6378.137;

	double Wrap360(double Deg)
	{
		double R = FMath::Fmod(Deg, 360.0);
		return (R < 0.0) ? (R + 360.0) : R;
	}

	double SinD(double Deg) { return FMath::Sin(Deg * Deg2Rad); }
	double CosD(double Deg) { return FMath::Cos(Deg * Deg2Rad); }
	double TanD(double Deg) { return FMath::Tan(Deg * Deg2Rad); }

	double ComputeJulianDateUT(int32 Year, int32 Month, int32 Day, double LocalHour, double TimezoneOffsetHours)
	{
		int32 Y = Year;
		int32 M = Month;
		if (M <= 2)
		{
			Y -= 1;
			M += 12;
		}
		const int32 A = Y / 100;
		const int32 B = 2 - A + (A / 4);
		const double JD0 = FMath::FloorToDouble(365.25 * (Y + 4716))
			+ FMath::FloorToDouble(30.6001 * (M + 1))
			+ static_cast<double>(Day) + static_cast<double>(B) - 1524.5;
		const double UtHours = LocalHour - TimezoneOffsetHours;
		return JD0 + UtHours / 24.0;
	}

	// Smooth Saemundsson atmospheric refraction (degrees), tapered cleanly below horizon so sunset/moonset have no jump.
	double ComputeRefractionDeg(double GeomAltDeg)
	{
		if (GeomAltDeg <= -2.5)
		{
			return 0.0;
		}
		const double EvalAlt = FMath::Max(GeomAltDeg, -0.75);
		const double Arg = EvalAlt + 10.3 / (EvalAlt + 5.11);
		const double RefrArcMin = 1.02 / FMath::Max(TanD(Arg), 1e-4);
		const double RefrDeg = FMath::Clamp(RefrArcMin / 60.0, 0.0, 0.65);
		const double Fade = FMath::SmoothStep(-2.5, -0.75, GeomAltDeg);
		return RefrDeg * Fade;
	}

	// Convert equatorial (RA, Dec) in degrees to horizontal (Az clockwise from True North, Alt) at (LatDeg, LSTDeg).
	void EquatorialToHorizontal(
		double RaDeg,
		double DecDeg,
		double LatDeg,
		double LstDeg,
		double& OutAzimuthDeg,
		double& OutAltitudeDeg)
	{
		const double HaDeg = Wrap360(LstDeg - RaDeg);
		const double SinAlt = FMath::Clamp(
			SinD(LatDeg) * SinD(DecDeg) + CosD(LatDeg) * CosD(DecDeg) * CosD(HaDeg),
			-1.0, 1.0);
		OutAltitudeDeg = FMath::Asin(SinAlt) * Rad2Deg;

		const double Y = -CosD(DecDeg) * SinD(HaDeg);
		const double X = SinD(DecDeg) * CosD(LatDeg) - CosD(DecDeg) * SinD(LatDeg) * CosD(HaDeg);
		OutAzimuthDeg = Wrap360(FMath::Atan2(Y, X) * Rad2Deg);
	}

	FString Phase01ToName(float Phase01)
	{
		if (Phase01 < 0.03f || Phase01 >= 0.97f) { return TEXT("New Moon"); }
		if (Phase01 < 0.22f) { return TEXT("Waxing Crescent"); }
		if (Phase01 < 0.28f) { return TEXT("First Quarter"); }
		if (Phase01 < 0.47f) { return TEXT("Waxing Gibbous"); }
		if (Phase01 < 0.53f) { return TEXT("Full Moon"); }
		if (Phase01 < 0.72f) { return TEXT("Waning Gibbous"); }
		if (Phase01 < 0.78f) { return TEXT("Last Quarter"); }
		return TEXT("Waning Crescent");
	}

	bool IsLeapYear(int32 Year)
	{
		return (Year % 4 == 0 && Year % 100 != 0) || (Year % 400 == 0);
	}

	int32 DaysInMonth(int32 Year, int32 Month)
	{
		static const int32 Days[] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
		const int32 ClampedM = FMath::Clamp(Month, 1, 12);
		if (ClampedM == 2 && IsLeapYear(Year))
		{
			return 29;
		}
		return Days[ClampedM - 1];
	}
}

FVector UUSCCelestialLibrary::CompassAzimuthElevationToDirectionToBody(float AzimuthDeg, float ElevationDeg)
{
	// Project convention (Docs/CONVENTIONS.md §2.3): +X = East, -Y = North (+Y = South), +Z = Up.
	// Compass AzimuthDeg: 0 = North, 90 = East, 180 = South, 270 = West.
	const double Az = static_cast<double>(AzimuthDeg);
	const double Alt = static_cast<double>(ElevationDeg);
	const double CosAlt = CosD(Alt);
	return FVector(
		static_cast<float>(CosAlt * SinD(Az)),
		static_cast<float>(-CosAlt * CosD(Az)),
		static_cast<float>(SinD(Alt))).GetSafeNormal();
}

FRotator UUSCCelestialLibrary::CompassAzimuthElevationToLightRotation(float FromAzimuthDeg, float ElevationDeg)
{
	// DirectionalLight shines along its local +X forward vector = -DirectionToBody.
	// Forward(Pitch=-Alt, Yaw=Az+90) = (cos(Alt)*(-sin(Az)), cos(Alt)*cos(Az), -sin(Alt)) = -DirectionToBody.
	return FRotator(-ElevationDeg, FMath::UnwindDegrees(FromAzimuthDeg + 90.0f), 0.0f);
}

void UUSCCelestialLibrary::AdvanceCalendarDateTime(
	int32& InOutYear,
	int32& InOutMonth,
	int32& InOutDay,
	float& InOutLocalHour,
	double DeltaHours)
{
	double Hour = static_cast<double>(InOutLocalHour) + DeltaHours;
	while (Hour >= 24.0)
	{
		Hour -= 24.0;
		InOutDay += 1;
		const int32 Dim = DaysInMonth(InOutYear, InOutMonth);
		if (InOutDay > Dim)
		{
			InOutDay = 1;
			InOutMonth += 1;
			if (InOutMonth > 12)
			{
				InOutMonth = 1;
				InOutYear += 1;
			}
		}
	}
	while (Hour < 0.0)
	{
		Hour += 24.0;
		InOutDay -= 1;
		if (InOutDay < 1)
		{
			InOutMonth -= 1;
			if (InOutMonth < 1)
			{
				InOutMonth = 12;
				InOutYear -= 1;
			}
			InOutDay = DaysInMonth(InOutYear, InOutMonth);
		}
	}
	InOutLocalHour = static_cast<float>(Hour);
}

FUSCCelestialState UUSCCelestialLibrary::ComputeCelestialState(
	int32 Year,
	int32 Month,
	int32 Day,
	float LocalHour,
	float LatitudeDeg,
	float LongitudeDeg,
	float TimezoneOffsetHours)
{
	FUSCCelestialState Out;
	Out.Year = Year;
	Out.Month = FMath::Clamp(Month, 1, 12);
	Out.Day = FMath::Clamp(Day, 1, DaysInMonth(Year, Out.Month));
	Out.LocalHour = LocalHour;

	const double JD = ComputeJulianDateUT(Out.Year, Out.Month, Out.Day, static_cast<double>(LocalHour), static_cast<double>(TimezoneOffsetHours));
	Out.JulianDateUT = JD;

	const double d = JD - 2451545.0;
	const double T = d / 36525.0;

	// Greenwich & Local Mean Sidereal Time (degrees)
	const double GmstDeg = Wrap360(280.46061837 + 360.98564736629 * d + 0.000387933 * T * T - (T * T * T) / 38710000.0);
	const double LstDeg = Wrap360(GmstDeg + static_cast<double>(LongitudeDeg));

	// Mean obliquity of the ecliptic (degrees)
	const double EpsDeg = 23.4392911 - 0.013004167 * T;

	// =========================================================================
	// 1. SOLAR EPHEMERIS (Jean Meeus Ch. 25, accuracy < 0.01 deg)
	// =========================================================================
	const double SunL0 = Wrap360(280.46646 + 36000.76983 * T + 0.0003032 * T * T);
	const double SunM = Wrap360(357.52911 + 35999.05029 * T - 0.0001537 * T * T);
	const double SunC =
		(1.914602 - 0.004817 * T - 0.000014 * T * T) * SinD(SunM)
		+ (0.019993 - 0.000101 * T) * SinD(2.0 * SunM)
		+ 0.000289 * SinD(3.0 * SunM);
	const double SunTrueLon = Wrap360(SunL0 + SunC);
	const double Omega = 125.04 - 1934.136 * T;
	const double SunAppLon = Wrap360(SunTrueLon - 0.00569 - 0.00478 * SinD(Omega));
	const double EpsApp = EpsDeg + 0.00256 * CosD(Omega);

	const double SunRaDeg = Wrap360(FMath::Atan2(CosD(EpsApp) * SinD(SunAppLon), CosD(SunAppLon)) * Rad2Deg);
	const double SunDecDeg = FMath::Asin(FMath::Clamp(SinD(EpsApp) * SinD(SunAppLon), -1.0, 1.0)) * Rad2Deg;

	double SunAzDeg = 180.0;
	double SunGeomAltDeg = 0.0;
	EquatorialToHorizontal(SunRaDeg, SunDecDeg, static_cast<double>(LatitudeDeg), LstDeg, SunAzDeg, SunGeomAltDeg);
	const double SunAppAltDeg = SunGeomAltDeg + ComputeRefractionDeg(SunGeomAltDeg);

	Out.Sun.AzimuthDeg = static_cast<float>(SunAzDeg);
	Out.Sun.GeometricAltitudeDeg = static_cast<float>(SunGeomAltDeg);
	Out.Sun.AltitudeDeg = static_cast<float>(SunAppAltDeg);
	Out.Sun.DirectionToBodyUE = CompassAzimuthElevationToDirectionToBody(Out.Sun.AzimuthDeg, Out.Sun.AltitudeDeg);
	Out.Sun.LightRotationUE = CompassAzimuthElevationToLightRotation(Out.Sun.AzimuthDeg, Out.Sun.AltitudeDeg);
	Out.Sun.bAboveHorizon = (Out.Sun.AltitudeDeg > -0.5f);

	// =========================================================================
	// 2. LUNAR EPHEMERIS (Jean Meeus Ch. 47 truncated series + topocentric parallax)
	// =========================================================================
	const double Lp = Wrap360(218.3164477 + 481267.88123421 * T - 0.0015786 * T * T);
	const double D  = Wrap360(297.8501921 + 445267.1114034 * T - 0.0018819 * T * T);
	const double Ms = Wrap360(357.5291092 + 35999.0502909 * T - 0.0001536 * T * T);
	const double Mm = Wrap360(134.9633964 + 477198.8675055 * T + 0.0087414 * T * T);
	const double F  = Wrap360(93.2720950  + 483202.0175233 * T - 0.0036539 * T * T);

	const double dLon =
		6.288774 * SinD(Mm)
		+ 1.274027 * SinD(2.0 * D - Mm)
		+ 0.658314 * SinD(2.0 * D)
		+ 0.213618 * SinD(2.0 * Mm)
		- 0.185116 * SinD(Ms)
		- 0.114332 * SinD(2.0 * F)
		+ 0.058793 * SinD(2.0 * D - 2.0 * Mm)
		+ 0.057066 * SinD(2.0 * D - Ms - Mm)
		+ 0.053322 * SinD(2.0 * D + Mm)
		+ 0.045758 * SinD(2.0 * D - Ms)
		- 0.040923 * SinD(Ms - Mm)
		- 0.034720 * SinD(D)
		- 0.030383 * SinD(Ms + Mm)
		+ 0.015327 * SinD(2.0 * D - 2.0 * F)
		- 0.012528 * SinD(Mm + 2.0 * F)
		+ 0.010980 * SinD(Mm - 2.0 * F);

	const double MoonLonDeg = Wrap360(Lp + dLon);
	const double MoonLatDeg =
		5.128122 * SinD(F)
		+ 0.280602 * SinD(Mm + F)
		+ 0.277693 * SinD(Mm - F)
		+ 0.173237 * SinD(2.0 * D - F)
		+ 0.055413 * SinD(2.0 * D - Mm + F)
		+ 0.046271 * SinD(2.0 * D - Mm - F)
		+ 0.032573 * SinD(2.0 * D + F)
		+ 0.017198 * SinD(2.0 * Mm + F);

	const double MoonDistKm =
		385000.56
		- 20905.355 * CosD(Mm)
		- 3699.111 * CosD(2.0 * D - Mm)
		- 2955.968 * CosD(2.0 * D)
		- 569.925 * CosD(2.0 * Mm);

	const double SinMoonDec = FMath::Clamp(
		SinD(MoonLatDeg) * CosD(EpsApp) + CosD(MoonLatDeg) * SinD(EpsApp) * SinD(MoonLonDeg),
		-1.0, 1.0);
	const double MoonDecDeg = FMath::Asin(SinMoonDec) * Rad2Deg;
	const double MoonRaDeg = Wrap360(
		FMath::Atan2(SinD(MoonLonDeg) * CosD(EpsApp) - TanD(MoonLatDeg) * SinD(EpsApp), CosD(MoonLonDeg)) * Rad2Deg);

	double MoonAzDeg = 180.0;
	double MoonGeoAltDeg = 0.0;
	EquatorialToHorizontal(MoonRaDeg, MoonDecDeg, static_cast<double>(LatitudeDeg), LstDeg, MoonAzDeg, MoonGeoAltDeg);

	// Topocentric lunar parallax correction (~0.95 deg near horizon) + atmospheric refraction
	const double ParallaxDeg = FMath::Asin(FMath::Clamp(EarthRadiusKm / FMath::Max(MoonDistKm, 300000.0), 0.0, 0.1)) * Rad2Deg * CosD(MoonGeoAltDeg);
	const double MoonTopoAltDeg = MoonGeoAltDeg - ParallaxDeg;
	const double MoonAppAltDeg = MoonTopoAltDeg + ComputeRefractionDeg(MoonTopoAltDeg);

	Out.Moon.AzimuthDeg = static_cast<float>(MoonAzDeg);
	Out.Moon.GeometricAltitudeDeg = static_cast<float>(MoonTopoAltDeg);
	Out.Moon.AltitudeDeg = static_cast<float>(MoonAppAltDeg);
	Out.Moon.DirectionToBodyUE = CompassAzimuthElevationToDirectionToBody(Out.Moon.AzimuthDeg, Out.Moon.AltitudeDeg);
	Out.Moon.LightRotationUE = CompassAzimuthElevationToLightRotation(Out.Moon.AzimuthDeg, Out.Moon.AltitudeDeg);
	Out.Moon.bAboveHorizon = (Out.Moon.AltitudeDeg > -0.5f);

	// Exact lunar phase & illuminated fraction
	const double CosElong = FMath::Clamp(
		SinD(SunDecDeg) * SinD(MoonDecDeg) + CosD(SunDecDeg) * CosD(MoonDecDeg) * CosD(SunRaDeg - MoonRaDeg),
		-1.0, 1.0);
	Out.MoonIllumination = static_cast<float>(FMath::Clamp(0.5 * (1.0 - CosElong), 0.0, 1.0));
	Out.MoonPhase01 = static_cast<float>(Wrap360(MoonLonDeg - SunAppLon) / 360.0);
	Out.MoonPhaseName = Phase01ToName(Out.MoonPhase01);

	// Smooth twilight NightFactor (0 in daylight >= +2 deg, 1 by civil/nautical twilight <= -4.5 deg)
	Out.NightFactor = static_cast<float>(FMath::Clamp(1.0 - FMath::SmoothStep(-4.5, 2.0, SunAppAltDeg), 0.0, 1.0));
	return Out;
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FUSCHangzhouEphemerisTest,
	"USC.Weather.HangzhouEphemeris",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUSCHangzhouEphemerisTest::RunTest(const FString& Parameters)
{
	// 1. DirectionalLight forward vector MUST be exact opposite of DirectionToBodyUE across all compass bearings
	for (float Az = 0.0f; Az < 360.0f; Az += 30.0f)
	{
		for (float Alt = -15.0f; Alt <= 85.0f; Alt += 25.0f)
		{
			const FVector ToBody = UUSCCelestialLibrary::CompassAzimuthElevationToDirectionToBody(Az, Alt);
			const FRotator LightRot = UUSCCelestialLibrary::CompassAzimuthElevationToLightRotation(Az, Alt);
			const FVector LightFwd = LightRot.Vector().GetSafeNormal();
			const float Dot = FVector::DotProduct(ToBody, LightFwd);
			TestTrue(FString::Printf(TEXT("Light forward anti-parallel to body at Az=%.0f Alt=%.0f (dot=%.4f)"), Az, Alt, Dot),
				FMath::IsNearlyEqual(Dot, -1.0f, 1e-3f));
		}
	}

	// 2. Hangzhou Wulin (30.2741 N, 120.1551 E, UTC+8) seasonal solar noon altitude & due-South bearing
	const FUSCCelestialState SummerNoon = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 6, 21, 12.02f);
	const FUSCCelestialState EquinoxNoon = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 9, 23, 11.87f);
	const FUSCCelestialState WinterNoon = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 12, 21, 11.97f);

	TestTrue(FString::Printf(TEXT("Summer solstice noon alt ~83.2 deg (got %.2f)"), SummerNoon.Sun.AltitudeDeg),
		SummerNoon.Sun.AltitudeDeg > 82.0f && SummerNoon.Sun.AltitudeDeg < 84.5f);
	TestTrue(FString::Printf(TEXT("Equinox noon alt ~59.7 deg (got %.2f)"), EquinoxNoon.Sun.AltitudeDeg),
		EquinoxNoon.Sun.AltitudeDeg > 58.5f && EquinoxNoon.Sun.AltitudeDeg < 61.0f);
	TestTrue(FString::Printf(TEXT("Winter solstice noon alt ~36.3 deg (got %.2f)"), WinterNoon.Sun.AltitudeDeg),
		WinterNoon.Sun.AltitudeDeg > 35.0f && WinterNoon.Sun.AltitudeDeg < 37.5f);
	TestTrue(FString::Printf(TEXT("Equinox solar noon due South Az~180 (got %.2f)"), EquinoxNoon.Sun.AzimuthDeg),
		FMath::Abs(EquinoxNoon.Sun.AzimuthDeg - 180.0f) < 3.0f);

	// Shadow direction checks in project UE coords (+X East, -Y North, +Z Up):
	// Morning sun (East, Az~90): shadows cast West (-X)
	const FUSCCelestialState Morning = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 9, 26, 8.0f);
	const FVector MorningShadowDir = Morning.Sun.LightRotationUE.Vector();
	TestTrue(TEXT("Morning sun rises in East (Az 80..125)"), Morning.Sun.AzimuthDeg > 80.0f && Morning.Sun.AzimuthDeg < 125.0f);
	TestTrue(TEXT("Morning shadows fall West (LightFwd.X < -0.5)"), MorningShadowDir.X < -0.5f);

	// Noon sun (South, Az~180): shadows cast North (-Y)
	const FVector NoonShadowDir = EquinoxNoon.Sun.LightRotationUE.Vector();
	TestTrue(TEXT("Noon shadows fall North (LightFwd.Y < -0.3)"), NoonShadowDir.Y < -0.3f);

	// Late afternoon sun (West, Az~250..275): shadows cast East (+X)
	const FUSCCelestialState Afternoon = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 9, 26, 16.5f);
	const FVector AfternoonShadowDir = Afternoon.Sun.LightRotationUE.Vector();
	TestTrue(TEXT("Afternoon sun in West (Az 245..275)"), Afternoon.Sun.AzimuthDeg > 245.0f && Afternoon.Sun.AzimuthDeg < 275.0f);
	TestTrue(TEXT("Afternoon shadows fall East (LightFwd.X > 0.5)"), AfternoonShadowDir.X > 0.5f);

	// 3. Mid-Autumn Full Moon check (2026-09-26 night in Hangzhou):
	// Full moon occurs ~2026-09-27 00:49 CST -> on 2026-09-26 22:00 CST illumination > 0.99 and Moon high in SE/S sky!
	const FUSCCelestialState FullMoonNight = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 9, 26, 22.0f);
	TestTrue(FString::Printf(TEXT("2026-09-26 22:00 CST Full Moon illumination > 0.98 (got %.4f)"), FullMoonNight.MoonIllumination),
		FullMoonNight.MoonIllumination > 0.98f);
	TestTrue(FString::Printf(TEXT("2026-09-26 22:00 CST Full Moon high above horizon (got alt=%.2f)"), FullMoonNight.Moon.AltitudeDeg),
		FullMoonNight.Moon.AltitudeDeg > 35.0f && FullMoonNight.Moon.bAboveHorizon);
	TestFalse(TEXT("Sun well below horizon at 22:00 CST"), FullMoonNight.Sun.bAboveHorizon);
	TestTrue(TEXT("NightFactor == 1.0 at 22:00 CST"), FullMoonNight.NightFactor > 0.99f);

	// 4. First Quarter Moon check (~2026-09-19 20:00 CST: illumination near 0.50, Moon high in S/SW sky)
	const FUSCCelestialState QuarterMoon = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 9, 19, 20.0f);
	TestTrue(FString::Printf(TEXT("2026-09-19 Quarter Moon illumination 0.35..0.65 (got %.3f)"), QuarterMoon.MoonIllumination),
		QuarterMoon.MoonIllumination > 0.35f && QuarterMoon.MoonIllumination < 0.65f);

	// 5. Calendar date rollover check
	int32 Y = 2026, M = 12, D = 31;
	float H = 23.5f;
	UUSCCelestialLibrary::AdvanceCalendarDateTime(Y, M, D, H, 1.0);
	TestEqual(TEXT("Year rolls 2026 -> 2027"), Y, 2027);
	TestEqual(TEXT("Month rolls 12 -> 1"), M, 1);
	TestEqual(TEXT("Day rolls 31 -> 1"), D, 1);
	TestTrue(TEXT("Hour rolls 23.5+1 -> 0.5"), FMath::IsNearlyEqual(H, 0.5f, 1e-3f));

	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FUSCLosAngelesEphemerisTest,
	"USC.Weather.LosAngelesEphemeris",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUSCLosAngelesEphemerisTest::RunTest(const FString& Parameters)
{
	// Site: USC eQuad (34.0205 N, 118.2890 W). Reference values computed 2026-11-30 with the
	// independent Python library astral 3.2 (NOAA solar position, refraction included).
	const float Lat = static_cast<float>(UUSCCelestialLibrary::SiteLatitudeDeg);
	const float Lon = static_cast<float>(UUSCCelestialLibrary::SiteLongitudeDeg);
	const float PDT = -7.0f;
	const float PST = -8.0f;
	constexpr float TolDeg = 0.6f;

	struct FCase { int32 Y, M, D; float Hour; float Tz; float Az; float Alt; const TCHAR* Label; };
	const FCase Cases[] = {
		{ 2026, 10, 25, 14.5f,     PDT, 215.04f, 36.46f, TEXT("2026-10-25 14:30 PDT clear afternoon") },
		{ 2026, 10, 25, 17.5f,     PDT, 250.27f,  6.66f, TEXT("2026-10-25 17:30 PDT golden hour") },
		{ 2026, 10, 25,  8.0f,     PDT, 111.99f,  9.75f, TEXT("2026-10-25 08:00 PDT morning") },
		{ 2026, 12, 21, 11.8667f,  PST, 180.16f, 32.57f, TEXT("2026-12-21 11:52 PST winter solstice noon") },
		{ 2026,  6, 21, 12.9167f,  PDT, 179.94f, 79.42f, TEXT("2026-06-21 12:55 PDT summer solstice noon") },
	};
	for (const FCase& C : Cases)
	{
		const FUSCCelestialState S = UUSCCelestialLibrary::ComputeCelestialState(C.Y, C.M, C.D, C.Hour, Lat, Lon, C.Tz);
		TestTrue(FString::Printf(TEXT("%s altitude %.2f (got %.2f)"), C.Label, C.Alt, S.Sun.AltitudeDeg),
			FMath::Abs(S.Sun.AltitudeDeg - C.Alt) < TolDeg);
		// Near the zenith a small position error is a large azimuth error; scale the tolerance by 1/cos(alt).
		const float AzTol = TolDeg / FMath::Max(0.15f, FMath::Cos(FMath::DegreesToRadians(C.Alt)));
		TestTrue(FString::Printf(TEXT("%s azimuth %.2f (got %.2f)"), C.Label, C.Az, S.Sun.AzimuthDeg),
			FMath::Abs(FMath::FindDeltaAngleDegrees(S.Sun.AzimuthDeg, C.Az)) < AzTol);
	}

	// The same instant written in PDT and in PST must give the same sun.
	const FUSCCelestialState InPdt = UUSCCelestialLibrary::ComputeCelestialState(2026, 10, 25, 14.5f, Lat, Lon, PDT);
	const FUSCCelestialState InPst = UUSCCelestialLibrary::ComputeCelestialState(2026, 10, 25, 13.5f, Lat, Lon, PST);
	TestTrue(TEXT("14:30 PDT equals 13:30 PST"),
		FMath::Abs(InPdt.Sun.AzimuthDeg - InPst.Sun.AzimuthDeg) < 0.01f && FMath::Abs(InPdt.Sun.AltitudeDeg - InPst.Sun.AltitudeDeg) < 0.01f);

	// A daylight-saving clock time read with the standard-time offset is an hour off: the check that
	// catches a preset whose date is in PDT while the director still uses -8.
	const FUSCCelestialState WrongZone = UUSCCelestialLibrary::ComputeCelestialState(2026, 10, 25, 14.5f, Lat, Lon, PST);
	TestTrue(FString::Printf(TEXT("14:30 read as PST is more than 10 deg of azimuth away (got %.2f vs %.2f)"), WrongZone.Sun.AzimuthDeg, InPdt.Sun.AzimuthDeg),
		FMath::Abs(FMath::FindDeltaAngleDegrees(WrongZone.Sun.AzimuthDeg, InPdt.Sun.AzimuthDeg)) > 10.0f);

	// Afternoon sun is in the south-west: shadows fall north-east (+X east, -Y north).
	const FVector Shadow = InPdt.Sun.LightRotationUE.Vector();
	TestTrue(TEXT("Afternoon shadows fall east and north"), Shadow.X > 0.3f && Shadow.Y < -0.3f && Shadow.Z < -0.5f);

	// Near-full Moon risen in the east after dusk on the preset date (full Moon 2026-10-26 04:12 UTC).
	const FUSCCelestialState Night = UUSCCelestialLibrary::ComputeCelestialState(2026, 10, 25, 21.0f, Lat, Lon, PDT);
	TestTrue(FString::Printf(TEXT("2026-10-25 21:00 PDT Moon illumination > 0.97 (got %.3f)"), Night.MoonIllumination), Night.MoonIllumination > 0.97f);
	TestTrue(FString::Printf(TEXT("2026-10-25 21:00 PDT Moon above 20 deg (got %.2f)"), Night.Moon.AltitudeDeg), Night.Moon.AltitudeDeg > 20.0f);
	TestFalse(TEXT("Sun below horizon at 21:00 PDT"), Night.Sun.bAboveHorizon);

	return true;
}
#endif
