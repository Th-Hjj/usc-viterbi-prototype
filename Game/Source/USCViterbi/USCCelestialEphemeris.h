#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "USCCelestialEphemeris.generated.h"

/** Instantaneous horizontal & Unreal-world geometry of a celestial body (Sun or Moon). */
USTRUCT(BlueprintType)
struct USCVITERBI_API FUSCCelestialBodyState
{
	GENERATED_BODY()

	/** Astronomical compass azimuth clockwise from True North (0=N, 90=E, 180=S, 270=W). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float AzimuthDeg = 180.0f;

	/** Apparent altitude above horizon in degrees (includes smooth atmospheric refraction). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float AltitudeDeg = 45.0f;

	/** True geometric (unrefracted, topocentric for Moon) altitude in degrees. */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float GeometricAltitudeDeg = 45.0f;

	/** Unit vector in Unreal world space (+X East, -Y North, +Z Up) pointing FROM observer TO body. */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	FVector DirectionToBodyUE = FVector(0.0f, 0.7071f, 0.7071f);

	/** DirectionalLight actor rotation in Unreal world space shining FROM body onto ground. */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	FRotator LightRotationUE = FRotator(-45.0f, -90.0f, 0.0f);

	/** True when apparent center of body is above horizon (AltitudeDeg > -0.5 deg). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	bool bAboveHorizon = true;
};

/** Full solar-lunar ephemeris snapshot for a site date/time. */
USTRUCT(BlueprintType)
struct USCVITERBI_API FUSCCelestialState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	int32 Year = 2026;

	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	int32 Month = 9;

	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	int32 Day = 26;

	/** Local solar clock time in hours (0.0 .. 24.0, UTC+8 China Standard Time). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float LocalHour = 14.5f;

	/** Julian Date in Universal Time (UT). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	double JulianDateUT = 2461309.770833;

	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	FUSCCelestialBodyState Sun;

	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	FUSCCelestialBodyState Moon;

	/** Illuminated fraction of lunar disk (0.0 = New Moon, 0.5 = Quarter, 1.0 = Full Moon). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float MoonIllumination = 1.0f;

	/** Synodic lunar phase 0..1 (0.0=New, 0.25=First Quarter, 0.5=Full, 0.75=Last Quarter). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float MoonPhase01 = 0.5f;

	/** Human-readable lunar phase name. */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	FString MoonPhaseName;

	/** Smooth 0..1 day-to-night twilight factor derived from Sun altitude (+2 deg -> -4.5 deg). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Celestial")
	float NightFactor = 0.0f;
};

/**
 * Pure astronomical solar & lunar ephemeris solver validated against Hangzhou Wulin Square
 * (30.2741 deg N, 120.1551 deg E, UTC+8) and project coordinate conventions (+X East, -Y North, +Z Up).
 */
UCLASS()
class USCVITERBI_API UUSCCelestialLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Site defaults: USC Epstein Family Engineering Plaza, Los Angeles (PST; use -7 for daylight-saving dates). */
	static constexpr double SiteLatitudeDeg = 34.0205;
	static constexpr double SiteLongitudeDeg = -118.2890;
	static constexpr double SiteTimezoneOffsetHours = -8.0;

	/** Reference location the solver was validated against (Hangzhou Wulin Square, UTC+8). Used by the automation tests only. */
	static constexpr float ReferenceHangzhouLatitudeDeg = 30.2741f;
	static constexpr float ReferenceHangzhouLongitudeDeg = 120.1551f;
	static constexpr float ReferenceHangzhouTimezoneOffsetHours = 8.0f;

	static FUSCCelestialState ComputeReferenceHangzhouState(int32 Year, int32 Month, int32 Day, float LocalHour)
	{
		return ComputeCelestialState(Year, Month, Day, LocalHour,
			ReferenceHangzhouLatitudeDeg, ReferenceHangzhouLongitudeDeg, ReferenceHangzhouTimezoneOffsetHours);
	}

	/** Compute exact solar & lunar altitude, azimuth, phase, and Unreal light rotations for a site and local time. */
	UFUNCTION(BlueprintPure, Category = "USC|Celestial")
	static FUSCCelestialState ComputeCelestialState(
		int32 Year = 2026,
		int32 Month = 9,
		int32 Day = 26,
		float LocalHour = 14.5f,
		float LatitudeDeg = 34.0205f,
		float LongitudeDeg = -118.2890f,
		float TimezoneOffsetHours = -8.0f);

	/** Convert astronomical compass azimuth (0 N, 90 E, 180 S, 270 W) & altitude to Unreal world vector TO body. */
	UFUNCTION(BlueprintPure, Category = "USC|Celestial")
	static FVector CompassAzimuthElevationToDirectionToBody(float AzimuthDeg, float ElevationDeg);

	/** Convert astronomical compass azimuth (0 N, 90 E) & altitude to DirectionalLight actor rotation. */
	UFUNCTION(BlueprintPure, Category = "USC|Celestial")
	static FRotator CompassAzimuthElevationToLightRotation(float FromAzimuthDeg, float ElevationDeg);

	/** Advance (Year, Month, Day, LocalHour) cleanly across day/month/year boundaries. */
	static void AdvanceCalendarDateTime(int32& InOutYear, int32& InOutMonth, int32& InOutDay, float& InOutLocalHour, double DeltaHours);
};
