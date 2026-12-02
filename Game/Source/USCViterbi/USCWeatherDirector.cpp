#include "USCWeatherDirector.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "DynamicWindParameters.h"
#include "DynamicWindSubsystem.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Level.h"
#include "Engine/Light.h"
#include "Engine/PointLight.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/SpotLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "USCPuddleField.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
	const FName RigTag(TEXT("USC.Weather"));
	const FName SunLightTag(TEXT("USC.Weather.SunLight"));
	const FName MoonLightTag(TEXT("USC.Weather.MoonLight"));
	const FName StreetLightTag(TEXT("USC.Weather.StreetLight"));
	const FName PlazaLightTag(TEXT("USC.Weather.PlazaLight"));
	const FName CanopyFillTag(TEXT("USC.Weather.CanopyFill"));
	const FName FountainLightTag(TEXT("USC.Weather.FountainLight"));

	// Below this the key light is a moon or overcast urban glow; it cannot turn into the sun by rotating.
	constexpr float SunLikeLux = 100.0f;
	constexpr float DarkLux = 0.01f;

	float LerpLog(float A, float B, float Alpha)
	{
		return FMath::Exp(FMath::Lerp(FMath::Loge(FMath::Max(A, DarkLux)), FMath::Loge(FMath::Max(B, DarkLux)), Alpha));
	}

	// Supports true 0.0 clear-sky fog inscattering (so UE SkyAtmosphere drives clear-air height fog natively)
	// while still blending evenly in exposure stops to/from bright overcast cloud fog (2250 nits).
	float LerpFogLuminance(float A, float B, float Alpha)
	{
		if (Alpha <= 1e-4f) { return A; }
		if (Alpha >= 1.0f - 1e-4f) { return B; }
		if (A <= 1e-4f && B <= 1e-4f) { return 0.0f; }
		if (FMath::Max(A, B) <= 2.5f) { return FMath::Lerp(A, B, Alpha); }
		constexpr float FloorNits = 0.005f;
		return FMath::Exp(FMath::Lerp(FMath::Loge(FMath::Max(A, FloorNits)), FMath::Loge(FMath::Max(B, FloorNits)), Alpha));
	}

	float LerpAngle(float A, float B, float Alpha)
	{
		return A + FMath::FindDeltaAngleDegrees(A, B) * Alpha;
	}

	// Global celestial console-command bridge (applied cleanly on active director next Tick)
	enum class ETimeCmdType : uint8 { None, SetHour, SetDateHour, SetScale, PresetMode };
	ETimeCmdType GTimeCmdType = ETimeCmdType::None;
	int32 GTimeCmdYear = 2026;
	int32 GTimeCmdMonth = 9;
	int32 GTimeCmdDay = 26;
	float GTimeCmdHour = 14.5f;
	float GTimeCmdScale = 0.0f;
	uint32 GTimeCmdSeq = 0;

	bool GExposureLockCmdValue = true;
	uint32 GExposureLockCmdSeq = 0;

	// Per-director GPU-synchronized SkyLight + Lumen SurfaceCache + RadianceCache flush (zero header changes, zero sticky CVars):
	// Verified against UE 5.9 LumenRadianceCache.cpp:
	//   - `r.Lumen.ScreenProbeGather.RadianceCache` MUST remain 1 so the RadianceCache pass runs!
	//   - `r.Lumen.RadianceCache.ForceFullUpdate 1` executes AddClearUAVPass(Black) + unthrottled full probe retrace.
	//   Trigger tick : Save prior Temporal.MaxFramesAccumulated, TimeSlice=0, fast SurfaceCache UpdateFactors, RecaptureSky()
	//   Frames 1..4  : RecaptureSky() so Render Thread completes 6-face dark SkyLight cubemap + SH irradiance FIRST
	//   Frames 5..6  : SurfaceCache.Reset=1 rebuilds mesh cards under dark sky
	//   Frame 7      : SurfaceCache.Reset=0 populates mesh cards with dark lighting
	//   Frames 8..10 : RadianceCache.ForceFullUpdate=1 + RadianceCache.MaxFramesAccumulated=1 + ScreenProbeGather.Temporal=1
	//   Frame 11     : Restore RadianceCache.ForceFullUpdate=0 + RadianceCache.MaxFramesAccumulated=4
	//   Frame 14     : Restore ScreenProbeGather.Temporal.MaxFramesAccumulated to saved prior value
	//   Frame 22     : Restore TimeSlice=1 & SurfaceCache UpdateFactors to defaults (also guarded on EndPlay!)
	struct FPendingLightingFlush
	{
		int32 Frame = 0;
		bool bTriggeredThisTick = false;
		float SavedScreenProbeTemporalMaxFrames = 16.0f;
	};
	TMap<TWeakObjectPtr<const AUSCWeatherDirector>, FPendingLightingFlush> GPendingLightingFlush;

	void RestoreLightingFlushCVars(UWorld* World, float SavedScreenProbeTemporalMaxFrames)
	{
		if (World == nullptr || GEngine == nullptr) { return; }
		GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.Reset 0"));
		GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.ForceFullUpdate 0"));
		GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.MaxFramesAccumulated 4"));
		GEngine->Exec(World, *FString::Printf(TEXT("r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated %g"), SavedScreenProbeTemporalMaxFrames));
		GEngine->Exec(World, TEXT("r.SkyLight.RealTimeReflectionCapture.TimeSlice 1"));
		GEngine->Exec(World, TEXT("r.LumenScene.DirectLighting.UpdateFactor 32"));
		GEngine->Exec(World, TEXT("r.LumenScene.Radiosity.UpdateFactor 64"));
		GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.CardCaptureRefreshFraction 0.125"));
		GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.CardCaptureFactor 64"));
	}

	void TriggerLightingFlush(const AUSCWeatherDirector* Dir, UWorld* World, ASkyLight* SkyActor)
	{
		if (Dir == nullptr || World == nullptr) { return; }
		const bool bAlreadyActive = GPendingLightingFlush.Contains(Dir);
		FPendingLightingFlush& State = GPendingLightingFlush.FindOrAdd(Dir);
		if (!bAlreadyActive)
		{
			if (IConsoleVariable* TempVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated")))
			{
				State.SavedScreenProbeTemporalMaxFrames = FMath::Max(1.0f, TempVar->GetFloat());
			}
		}
		State.Frame = 0;
		State.bTriggeredThisTick = true;
		if (GEngine != nullptr)
		{
			GEngine->Exec(World, TEXT("r.SkyLight.RealTimeReflectionCapture.TimeSlice 0"));
			GEngine->Exec(World, TEXT("r.LumenScene.DirectLighting.UpdateFactor 1"));
			GEngine->Exec(World, TEXT("r.LumenScene.Radiosity.UpdateFactor 1"));
			GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.CardCaptureRefreshFraction 1"));
			GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.CardCaptureFactor 4"));
		}
		if (SkyActor != nullptr && SkyActor->GetLightComponent() != nullptr)
		{
			SkyActor->GetLightComponent()->RecaptureSky();
		}
	}

	void StepLightingFlush(const AUSCWeatherDirector* Dir, UWorld* World, ASkyLight* SkyActor)
	{
		FPendingLightingFlush* State = GPendingLightingFlush.Find(Dir);
		if (State == nullptr || World == nullptr || GEngine == nullptr) { return; }

		if (State->bTriggeredThisTick)
		{
			State->bTriggeredThisTick = false;
			return;
		}

		++State->Frame;
		if (State->Frame <= 4)
		{
			if (SkyActor != nullptr && SkyActor->GetLightComponent() != nullptr)
			{
				SkyActor->GetLightComponent()->RecaptureSky();
			}
		}
		else if (State->Frame == 5)
		{
			GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.Reset 1"));
		}
		else if (State->Frame == 7)
		{
			GEngine->Exec(World, TEXT("r.LumenScene.SurfaceCache.Reset 0"));
		}
		else if (State->Frame == 8)
		{
			GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.ForceFullUpdate 1"));
			GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.MaxFramesAccumulated 1"));
			GEngine->Exec(World, TEXT("r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated 1"));
		}
		else if (State->Frame == 11)
		{
			GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.ForceFullUpdate 0"));
			GEngine->Exec(World, TEXT("r.Lumen.RadianceCache.MaxFramesAccumulated 4"));
		}
		else if (State->Frame == 14)
		{
			GEngine->Exec(World, *FString::Printf(TEXT("r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated %g"), State->SavedScreenProbeTemporalMaxFrames));
		}
		else if (State->Frame >= 22)
		{
			RestoreLightingFlushCVars(World, State->SavedScreenProbeTemporalMaxFrames);
			GPendingLightingFlush.Remove(Dir);
		}
	}

	FAutoConsoleCommand CCmdTimeSet(
		TEXT("usc.Time.Set"),
		TEXT("Pin site local time (TimezoneOffsetHours) and enable astronomical Sun/Moon cycle: usc.Time.Set <LocalHour 0..24>"),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.Time.Set <LocalHour>"));
				return;
			}
			GTimeCmdHour = FMath::Fmod(FCString::Atof(*Args[0]), 24.0f);
			if (GTimeCmdHour < 0.0f) { GTimeCmdHour += 24.0f; }
			GTimeCmdType = ETimeCmdType::SetHour;
			++GTimeCmdSeq;
		}));

	FAutoConsoleCommand CCmdTimeSetDate(
		TEXT("usc.Time.SetDate"),
		TEXT("Set site date & optional local hour: usc.Time.SetDate <Year> <Month> <Day> [LocalHour]"),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 3)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.Time.SetDate <Year> <Month> <Day> [LocalHour]"));
				return;
			}
			GTimeCmdYear = FCString::Atoi(*Args[0]);
			GTimeCmdMonth = FMath::Clamp(FCString::Atoi(*Args[1]), 1, 12);
			GTimeCmdDay = FMath::Clamp(FCString::Atoi(*Args[2]), 1, 31);
			if (Args.Num() >= 4)
			{
				GTimeCmdHour = FMath::Fmod(FCString::Atof(*Args[3]), 24.0f);
				if (GTimeCmdHour < 0.0f) { GTimeCmdHour += 24.0f; }
			}
			GTimeCmdType = ETimeCmdType::SetDateHour;
			++GTimeCmdSeq;
		}));

	FAutoConsoleCommand CCmdTimeScale(
		TEXT("usc.Time.Scale"),
		TEXT("Set astronomical time-lapse rate in game minutes per real second (0=pause, 60=1 hr/s): usc.Time.Scale <MinPerSec>"),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.Time.Scale <GameMinutesPerRealSecond>"));
				return;
			}
			GTimeCmdScale = FMath::Clamp(FCString::Atof(*Args[0]), 0.0f, 720.0f);
			GTimeCmdType = ETimeCmdType::SetScale;
			++GTimeCmdSeq;
		}));

	FAutoConsoleCommand CCmdTimePresetMode(
		TEXT("usc.Time.PresetMode"),
		TEXT("Disable continuous astronomical time-of-day cycle and return to weather preset mode."),
		FConsoleCommandDelegate::CreateLambda([]()
		{
			GTimeCmdType = ETimeCmdType::PresetMode;
			++GTimeCmdSeq;
		}));

	FAutoConsoleCommand CCmdExposureLock(
		TEXT("usc.Exposure.Lock"),
		TEXT("Lock exposure Min==Max for CAL-01 calibration (1) or allow narrow +/-0.65 EV city-riding adaptation (0)."),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.Exposure.Lock <0|1>"));
				return;
			}
			GExposureLockCmdValue = (FCString::Atoi(*Args[0]) != 0);
			++GExposureLockCmdSeq;
		}));

	const TCHAR* DefaultWeatherMpcPath = TEXT("/Game/USC/Materials/MPC_Weather.MPC_Weather");
	const TCHAR* DefaultWindRainMpcPath = TEXT("/Game/USC/Weather/MPC_WindRain.MPC_WindRain");
	const TCHAR* DefaultCelestialMpcPath = TEXT("/Game/USC/Weather/MPC_Celestial.MPC_Celestial");

	// Common multiple of all Rain v4 wrap periods:
	//   - Hero rain box: 1200 x 1200 x 800 cm (with 0.05 speed steps -> 12000 cm sub-period = 10x XY, 15x Z)
	//   - Concentric cone tile heights: 400, 600, 1000 cm (with 0.8x/1.0x/1.2x layer rates -> exact integers)
	//   - Macro 20 m gust wave (0.5x advection / 2000 cm -> 60 exact cycles)
	constexpr double RainAdvectionWrapCm = 240000.0;
	constexpr double RainHorizontalCmPerMps = 44.0;
	constexpr double RainBaseFallSpeedCmPerSec = 1020.0;
	constexpr double FoliagePhaseWrapRad = 2.0 * UE_DOUBLE_PI * 1024.0;

	double WrapPositive(double Value, double Period)
	{
		double Remainder = FMath::Fmod(Value, Period);
		return (Remainder < 0.0) ? (Remainder + Period) : Remainder;
	}

	// Global wind override state (controlled via usc.Wind.Override / usc.Wind.ClearOverride or Blueprint)
	bool GWindOverrideActive = false;
	float GWindOverrideFromAzimuthDeg = 225.0f;
	float GWindOverrideSpeedMps = 6.0f;
	float GWindOverrideGustAmp = 1.1f;
	uint32 GWindOverrideSeq = 0;

	FAutoConsoleCommand CCmdWindOverride(
		TEXT("usc.Wind.Override"),
		TEXT("Override unified wind (trees + rain slant + eaves drips + shelter ground wetness): usc.Wind.Override <FromAzimuthDeg> <SpeedMps> [GustAmp]"),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 2)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.Wind.Override <FromAzimuthDeg> <SpeedMps> [GustAmp]"));
				return;
			}
			const float Az = FCString::Atof(*Args[0]);
			const float Spd = FMath::Clamp(FCString::Atof(*Args[1]), 0.0f, 30.0f);
			const float Gust = (Args.Num() >= 3) ? FMath::Clamp(FCString::Atof(*Args[2]), 0.0f, 5.0f) : FMath::Clamp(Spd * 0.18f, 0.0f, 4.0f);
			AUSCWeatherDirector::SetWindOverride(Az, Spd, Gust);
		}));

	FAutoConsoleCommand CCmdWindClearOverride(
		TEXT("usc.Wind.ClearOverride"),
		TEXT("Clear unified wind override and restore weather preset wind."),
		FConsoleCommandDelegate::CreateLambda([]()
		{
			AUSCWeatherDirector::ClearWindOverride();
		}));

	// Global falling-rain streak density override (usc.Rain.Density / usc.Rain.ClearDensity or Blueprint).
	bool GRainDensityOverrideActive = false;
	float GRainDensityOverride = 1.0f;

	FAutoConsoleCommand CCmdRainDensity(
		TEXT("usc.Rain.Density"),
		TEXT("Override the fraction of falling-rain streaks drawn (MPC RainStreakDensity): usc.Rain.Density <0..2>"),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.Rain.Density <0..2>"));
				return;
			}
			AUSCWeatherDirector::SetRainDensityOverride(FCString::Atof(*Args[0]));
		}));

	FAutoConsoleCommand CCmdRainClearDensity(
		TEXT("usc.Rain.ClearDensity"),
		TEXT("Clear the rain streak density override and restore the weather preset value."),
		FConsoleCommandDelegate::CreateLambda([]()
		{
			AUSCWeatherDirector::ClearRainDensityOverride();
		}));

	// Drip clock (Rain v6 Contract 1). Water on a fixture is a small store: it fills quickly once rain
	// arrives (film forms within seconds) and drains slowly after it stops (rims keep dripping for ~a minute).
	constexpr float DripRunoffRiseTauSec = 6.0f;
	constexpr float DripRunoffFallTauSec = 25.0f;
	constexpr float DripRateHzPerRunoff = 1.2f;
	// Emitter multipliers are multiples of 1/16, so 4096 * m_i is an integer and the wrap never jumps a phase.
	constexpr double DripPhaseWrap = 4096.0;
}

void AUSCWeatherDirector::SetRainDensityOverride(float Density)
{
	GRainDensityOverrideActive = true;
	GRainDensityOverride = FMath::Clamp(Density, 0.0f, 2.0f);
	UE_LOG(LogTemp, Log, TEXT("USCWeatherDirector: Rain streak density override ON -> %.3f"), GRainDensityOverride);
}

void AUSCWeatherDirector::ClearRainDensityOverride()
{
	GRainDensityOverrideActive = false;
	UE_LOG(LogTemp, Log, TEXT("USCWeatherDirector: Rain streak density override OFF (restoring preset density)"));
}

float AUSCWeatherDirector::GetEffectiveRainStreakDensity() const
{
	return GRainDensityOverrideActive ? GRainDensityOverride : CurrentRainStreakDensity;
}

float AUSCWeatherDirector::StepDripClock(double& InOutPhase, float& InOutRunoff, float RainIntensity, float DeltaSeconds, bool bSnap)
{
	const float Target = FMath::Clamp(RainIntensity, 0.0f, 1.0f);
	const float Dt = FMath::Max(DeltaSeconds, 0.0f);
	if (bSnap)
	{
		InOutRunoff = Target;
	}
	else if (Dt > 0.0f)
	{
		// Exact first-order step (stable for any dt): never overshoots, never goes negative.
		const float Tau = (Target > InOutRunoff) ? DripRunoffRiseTauSec : DripRunoffFallTauSec;
		InOutRunoff = FMath::Clamp(InOutRunoff + (Target - InOutRunoff) * (1.0f - FMath::Exp(-Dt / Tau)), 0.0f, 1.0f);
	}
	const float Rate = DripRateHzPerRunoff * InOutRunoff;
	// Integrating the rate (instead of shaders using Rate * Time) keeps every drop's phase continuous
	// when the rate changes, the same fix as the CPU rain advection.
	InOutPhase = WrapPositive(InOutPhase + static_cast<double>(Rate) * static_cast<double>(Dt), DripPhaseWrap);
	return Rate;
}

void AUSCWeatherDirector::SetWindOverride(float FromAzimuthDeg, float SpeedMps, float GustAmplitude)
{
	GWindOverrideActive = true;
	GWindOverrideFromAzimuthDeg = FromAzimuthDeg;
	GWindOverrideSpeedMps = FMath::Clamp(SpeedMps, 0.0f, 30.0f);
	GWindOverrideGustAmp = FMath::Clamp(GustAmplitude, 0.0f, 5.0f);
	++GWindOverrideSeq;
	UE_LOG(LogTemp, Log, TEXT("USCWeatherDirector: Wind override ON -> from=%.1f deg, speed=%.1f m/s, gust=%.2f"),
		GWindOverrideFromAzimuthDeg, GWindOverrideSpeedMps, GWindOverrideGustAmp);
}

void AUSCWeatherDirector::ClearWindOverride()
{
	GWindOverrideActive = false;
	++GWindOverrideSeq;
	UE_LOG(LogTemp, Log, TEXT("USCWeatherDirector: Wind override OFF (restoring preset wind)"));
}

AUSCWeatherDirector::AUSCWeatherDirector()
{
	PrimaryActorTick.bCanEverTick = true;

	Incoming = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Incoming"));
	Incoming->bUnbound = true;
	Incoming->Priority = 10.0f;
	Incoming->BlendWeight = 0.0f;
	SetRootComponent(Incoming);
}

void AUSCWeatherDirector::RefreshRigActorBindings()
{
	KeyLight = nullptr;
	MoonLight = nullptr;
	SkyLight = nullptr;
	Atmosphere = nullptr;
	Fog = nullptr;
	Clouds = nullptr;
	PostVolume = nullptr;
	StreetLights.Reset();
	PlazaLights.Reset();
	CanopyFillLights.Reset();
	FountainLights.Reset();

	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			RegisterRigActor(*It, /*bSyncImmediately=*/false);
		}
	}
}

void AUSCWeatherDirector::RegisterRigActor(AActor* Actor, bool bSyncImmediately)
{
	if (Actor == nullptr || !Actor->ActorHasTag(RigTag))
	{
		return;
	}
	if (ADirectionalLight* Directional = Cast<ADirectionalLight>(Actor))
	{
		const UDirectionalLightComponent* DirComp = Cast<UDirectionalLightComponent>(Directional->GetLightComponent());
		const bool bIsMoon = Actor->ActorHasTag(MoonLightTag)
			|| (DirComp != nullptr && DirComp->AtmosphereSunLightIndex == 1 && !Actor->ActorHasTag(SunLightTag));
		if (bIsMoon)
		{
			MoonLight = Directional;
		}
		else
		{
			KeyLight = Directional;
		}
	}
	else if (ASkyLight* Sky = Cast<ASkyLight>(Actor)) { SkyLight = Sky; }
	else if (ASkyAtmosphere* Air = Cast<ASkyAtmosphere>(Actor)) { Atmosphere = Air; }
	else if (AExponentialHeightFog* HeightFog = Cast<AExponentialHeightFog>(Actor)) { Fog = HeightFog; }
	else if (AVolumetricCloud* Cloud = Cast<AVolumetricCloud>(Actor)) { Clouds = Cloud; }
	else if (APostProcessVolume* Volume = Cast<APostProcessVolume>(Actor)) { PostVolume = Volume; }
	else if (ALight* LightActor = Cast<ALight>(Actor))
	{
		uint8 Category = 0;
		TArray<TWeakObjectPtr<ALight>>* Bucket = nullptr;
		if (Actor->ActorHasTag(PlazaLightTag)) { Category = 1; Bucket = &PlazaLights; }
		else if (Actor->ActorHasTag(CanopyFillTag)) { Category = 2; Bucket = &CanopyFillLights; }
		else if (Actor->ActorHasTag(FountainLightTag)) { Category = 3; Bucket = &FountainLights; }
		else if (Actor->ActorHasTag(StreetLightTag)) { Category = 0; Bucket = &StreetLights; }
		else if (Actor->IsA<ASpotLight>()) { Category = 0; Bucket = &StreetLights; }
		else if (Actor->IsA<APointLight>()) { Category = 3; Bucket = &FountainLights; }

		if (Bucket != nullptr)
		{
			Bucket->AddUnique(LightActor);
			if (bSyncImmediately)
			{
				SyncSingleLocalLight(LightActor, Category);
			}
		}
	}
}

void AUSCWeatherDirector::HandleLevelAddedToWorld(ULevel* InLevel, UWorld* InWorld)
{
	if (InLevel == nullptr || InWorld != GetWorld())
	{
		return;
	}
	for (AActor* Actor : InLevel->Actors)
	{
		RegisterRigActor(Actor, /*bSyncImmediately=*/true);
	}
}

void AUSCWeatherDirector::HandleActorSpawned(AActor* SpawnedActor)
{
	RegisterRigActor(SpawnedActor, /*bSyncImmediately=*/true);
}

void AUSCWeatherDirector::SyncSingleLocalLight(ALight* LightActor, uint8 CategoryIdx) const
{
	if (LightActor == nullptr)
	{
		return;
	}
	ULightComponent* Light = LightActor->GetLightComponent();
	if (Light == nullptr)
	{
		return;
	}
	float Lumens = CurrentStreetLumens;
	float Haze = CurrentStreetHaze;
	bool bSetHaze = true;
	switch (CategoryIdx)
	{
	case 1: Lumens = CurrentPlazaLumens; Haze = CurrentStreetHaze * 0.6f; break;
	case 2: Lumens = CurrentCanopyLumens; Haze = CurrentStreetHaze * 0.35f; break;
	case 3: Lumens = CurrentFountainLumens; bSetHaze = false; break;
	default: break;
	}
	Light->SetIntensity(Lumens);
	if (bSetHaze)
	{
		Light->SetVolumetricScatteringIntensity(Haze);
	}
	Light->SetVisibility(Lumens > 1.0f);
}

void AUSCWeatherDirector::ApplyLocalLightsState(
	float StreetLumens,
	float StreetHaze,
	float PlazaLumens,
	float CanopyLumens,
	float FountainLumens)
{
	CurrentStreetLumens = StreetLumens;
	CurrentStreetHaze = StreetHaze;
	CurrentPlazaLumens = PlazaLumens;
	CurrentCanopyLumens = CanopyLumens;
	CurrentFountainLumens = FountainLumens;

	auto SyncBucket = [this](TArray<TWeakObjectPtr<ALight>>& Bucket, uint8 CategoryIdx)
	{
		for (int32 i = Bucket.Num() - 1; i >= 0; --i)
		{
			if (ALight* Lamp = Bucket[i].Get())
			{
				SyncSingleLocalLight(Lamp, CategoryIdx);
			}
			else
			{
				Bucket.RemoveAtSwap(i, EAllowShrinking::No);
			}
		}
	};

	SyncBucket(StreetLights, 0);
	SyncBucket(PlazaLights, 1);
	SyncBucket(CanopyFillLights, 2);
	SyncBucket(FountainLights, 3);
}

void AUSCWeatherDirector::ApplyExposureToPostSettings(FPostProcessSettings& Settings, float CenterEV100) const
{
	const float HalfRange = bLockExposureForCalibration ? 0.0f : FMath::Max(0.0f, GameplayExposureHalfRangeEV);
	Settings.bOverride_AutoExposureMethod = true;
	Settings.AutoExposureMethod = EAutoExposureMethod::AEM_Histogram;
	Settings.bOverride_AutoExposureMinBrightness = true;
	Settings.bOverride_AutoExposureMaxBrightness = true;
	Settings.AutoExposureMinBrightness = CenterEV100 - HalfRange;
	Settings.AutoExposureMaxBrightness = CenterEV100 + HalfRange;
	Settings.bOverride_AutoExposureBias = true;
	Settings.AutoExposureBias = 0.0f;
}

void AUSCWeatherDirector::BeginPlay()
{
	Super::BeginPlay();

	RefreshRigActorBindings();

	// Listen for World Partition streamed-in city cells & runtime-spawned district lights across all of Hangzhou.
	LevelAddedHandle = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &AUSCWeatherDirector::HandleLevelAddedToWorld);
	if (UWorld* World = GetWorld())
	{
		ActorSpawnedHandle = World->AddOnActorSpawnedHandler(
			FOnActorSpawned::FDelegate::CreateUObject(this, &AUSCWeatherDirector::HandleActorSpawned));
	}

	if (Collection == nullptr)
	{
		Collection = LoadObject<UMaterialParameterCollection>(nullptr, DefaultWeatherMpcPath);
	}
	if (WindRainCollection == nullptr)
	{
		WindRainCollection = LoadObject<UMaterialParameterCollection>(nullptr, DefaultWindRainMpcPath);
	}
	if (CelestialCollection == nullptr)
	{
		CelestialCollection = LoadObject<UMaterialParameterCollection>(nullptr, DefaultCelestialMpcPath);
	}

	const FUSCWeatherPreset* Saved = FindPreset(InitialPreset);
	if (Saved == nullptr && Presets.Num() > 0)
	{
		Saved = &Presets[0];
	}
	if (Saved != nullptr)
	{
		Source = *Saved;
		Target = *Saved;
		CurrentWetness = Saved->Wetness;
		CurrentRainIntensity = Saved->RainIntensity;
		CurrentRainStreakDensity = Saved->RainStreakDensity;
		CurrentNightLights = Saved->NightLights;
		CurrentNightEmissiveScale = Saved->NightEmissiveScale;
		CurrentExposureEV100 = Saved->ExposureEV100;
		CurrentStreetLumens = Saved->StreetLightLumens;
		CurrentStreetHaze = Saved->StreetLightHaze;
		CurrentPlazaLumens = Saved->PlazaLightLumens;
		CurrentCanopyLumens = Saved->CanopyFillLumens;
		CurrentFountainLumens = Saved->FountainLightLumens;
		CurrentWindAzimuthDeg = Saved->WindFromAzimuthDeg;
		CurrentWindSpeedMps = Saved->WindSpeedMps;
		CurrentWindGustAmp = Saved->WindGustAmplitude;
		CelestialYear = Saved->AnchorYear;
		CelestialMonth = Saved->AnchorMonth;
		CelestialDay = Saved->AnchorDay;
		CelestialLocalHour = Saved->AnchorLocalHour;

		if (Collection != nullptr)
		{
			UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Wetness"), CurrentWetness);
			UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("RainIntensity"), CurrentRainIntensity);
			UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("NightLights"), CurrentNightLights);
			UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("NightEmissiveScale"), CurrentNightEmissiveScale);
		}
		if (PostVolume != nullptr)
		{
			ApplyExposureToPostSettings(PostVolume->Settings, CurrentExposureEV100);
		}
	}

	LastTimeCommandSeq = GTimeCmdSeq;
	LastExposureLockSeq = GExposureLockCmdSeq;
	UpdateUnifiedWind(0.0f, /*bSnapWetness=*/true, /*bSnapRunoff=*/true);
	UpdateCelestialSystem(0.0f, /*bForceSkyRecapture=*/false);
}

void AUSCWeatherDirector::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (LevelAddedHandle.IsValid())
	{
		FWorldDelegates::LevelAddedToWorld.Remove(LevelAddedHandle);
		LevelAddedHandle.Reset();
	}
	if (ActorSpawnedHandle.IsValid())
	{
		if (UWorld* World = GetWorld())
		{
			World->RemoveOnActorSpawnedHandler(ActorSpawnedHandle);
		}
		ActorSpawnedHandle.Reset();
	}
	if (FPendingLightingFlush* State = GPendingLightingFlush.Find(this))
	{
		RestoreLightingFlushCVars(GetWorld(), State->SavedScreenProbeTemporalMaxFrames);
		GPendingLightingFlush.Remove(this);
	}
	Super::EndPlay(EndPlayReason);
}

const FUSCWeatherPreset* AUSCWeatherDirector::FindPreset(FName PresetName) const
{
	return Presets.FindByPredicate([PresetName](const FUSCWeatherPreset& Preset) { return Preset.Name == PresetName; });
}

bool AUSCWeatherDirector::ApplyPresetImmediate(FName PresetName)
{
	const FUSCWeatherPreset* Preset = FindPreset(PresetName);
	if (Preset == nullptr)
	{
		UE_LOG(LogTemp, Warning, TEXT("USCWeatherDirector::ApplyPresetImmediate: no preset named %s"), *PresetName.ToString());
		return false;
	}

	RefreshRigActorBindings();
	if (Collection == nullptr) { Collection = LoadObject<UMaterialParameterCollection>(nullptr, DefaultWeatherMpcPath); }
	if (WindRainCollection == nullptr) { WindRainCollection = LoadObject<UMaterialParameterCollection>(nullptr, DefaultWindRainMpcPath); }
	if (CelestialCollection == nullptr) { CelestialCollection = LoadObject<UMaterialParameterCollection>(nullptr, DefaultCelestialMpcPath); }

	const float PrevEV100 = CurrentExposureEV100;
	const bool bPrevAtmoSun = Target.bAtmosphereSunLight;
	bDynamicTimeOfDay = false;
	TimeScaleMinutesPerSecond = 0.0f;
	bBlending = false;
	Queued = NAME_None;
	Source = *Preset;
	Target = *Preset;
	InitialPreset = Preset->Name;

	ApplyBlend(1.0f, /*bForceSkyRecapture=*/true);
	if (PostVolume != nullptr)
	{
		PostVolume->Settings = Target.PostProcess;
		ApplyExposureToPostSettings(PostVolume->Settings, Target.ExposureEV100);
	}
	if (Incoming != nullptr)
	{
		Incoming->BlendWeight = 0.0f;
	}
	UpdateUnifiedWind(0.0f, /*bSnapWetness=*/true, /*bSnapRunoff=*/true);
	if (FMath::Abs(Target.ExposureEV100 - PrevEV100) >= 3.0f || bPrevAtmoSun != Target.bAtmosphereSunLight)
	{
		TriggerLightingFlush(this, GetWorld(), SkyLight);
	}
	return true;
}

FUSCWeatherPreset AUSCWeatherDirector::SnapshotBlendedPreset(const FUSCWeatherPreset& A, const FUSCWeatherPreset& B, float RawAlpha)
{
	const float Alpha = FMath::Clamp(RawAlpha, 0.0f, 1.0f);
	if (Alpha <= 1e-4f) { return A; }
	if (Alpha >= 1.0f - 1e-4f) { return B; }

	const FUSCWeatherPreset& Nearer = Alpha < 0.5f ? A : B;
	FUSCWeatherPreset Out = Nearer;
	Out.Name = FName(TEXT("__BlendedSnapshot__"));

	if (A.SunLux >= SunLikeLux && B.SunLux >= SunLikeLux)
	{
		Out.SunFromAzimuthDeg = LerpAngle(A.SunFromAzimuthDeg, B.SunFromAzimuthDeg, Alpha);
		Out.SunElevationDeg = FMath::Lerp(A.SunElevationDeg, B.SunElevationDeg, Alpha);
		Out.SunLux = LerpLog(A.SunLux, B.SunLux, Alpha);
		Out.bSunDirect = (Out.SunElevationDeg > 0.1f) && (Nearer.bSunDirect || A.bSunDirect != B.bSunDirect);
	}
	else
	{
		Out.SunFromAzimuthDeg = Nearer.SunFromAzimuthDeg;
		Out.SunElevationDeg = Nearer.SunElevationDeg;
		Out.SunLux = Alpha < 0.5f ? LerpLog(A.SunLux, DarkLux, Alpha * 2.0f) : LerpLog(DarkLux, B.SunLux, Alpha * 2.0f - 1.0f);
		Out.bSunDirect = Nearer.bSunDirect && (Out.SunElevationDeg > 0.1f);
	}
	Out.SunColor = FMath::Lerp(A.SunColor, B.SunColor, Alpha);
	Out.SunSourceAngleDeg = FMath::Lerp(A.SunSourceAngleDeg, B.SunSourceAngleDeg, Alpha);
	Out.SunVolumetricScattering = FMath::Lerp(A.SunVolumetricScattering, B.SunVolumetricScattering, Alpha);
	Out.bAtmosphereSunLight = Nearer.bAtmosphereSunLight;

	Out.SkyLightIntensity = FMath::Lerp(A.SkyLightIntensity, B.SkyLightIntensity, Alpha);
	Out.LowerHemisphereColor = FMath::Lerp(A.LowerHemisphereColor, B.LowerHemisphereColor, Alpha);
	Out.MieScatteringScale = FMath::Lerp(A.MieScatteringScale, B.MieScatteringScale, Alpha);
	Out.RayleighScatteringScale = FMath::Lerp(A.RayleighScatteringScale, B.RayleighScatteringScale, Alpha);
	Out.SkyLuminanceFactor = FMath::Lerp(A.SkyLuminanceFactor, B.SkyLuminanceFactor, Alpha);
	Out.bClouds = Nearer.bClouds;

	Out.FogDensity = FMath::Lerp(A.FogDensity, B.FogDensity, Alpha);
	Out.FogHeightFalloff = FMath::Lerp(A.FogHeightFalloff, B.FogHeightFalloff, Alpha);
	Out.FogStartDistanceCm = FMath::Lerp(A.FogStartDistanceCm, B.FogStartDistanceCm, Alpha);
	Out.FogMaxOpacity = FMath::Lerp(A.FogMaxOpacity, B.FogMaxOpacity, Alpha);
	Out.FogInscattering = FLinearColor(
		LerpFogLuminance(A.FogInscattering.R, B.FogInscattering.R, Alpha),
		LerpFogLuminance(A.FogInscattering.G, B.FogInscattering.G, Alpha),
		LerpFogLuminance(A.FogInscattering.B, B.FogInscattering.B, Alpha));
	Out.bVolumetricFog = Nearer.bVolumetricFog;
	Out.FogExtinctionScale = FMath::Lerp(A.FogExtinctionScale, B.FogExtinctionScale, Alpha);
	Out.FogAlbedo = FMath::Lerp(A.FogAlbedo, B.FogAlbedo, Alpha);

	Out.ExposureEV100 = FMath::Lerp(A.ExposureEV100, B.ExposureEV100, Alpha);
	Out.Wetness = FMath::Lerp(A.Wetness, B.Wetness, Alpha);
	Out.RainIntensity = FMath::Lerp(A.RainIntensity, B.RainIntensity, Alpha);
	Out.RainStreakDensity = FMath::Lerp(A.RainStreakDensity, B.RainStreakDensity, Alpha);
	Out.NightLights = FMath::Lerp(A.NightLights, B.NightLights, Alpha);
	Out.NightEmissiveScale = LerpLog(A.NightEmissiveScale, B.NightEmissiveScale, Alpha);

	Out.StreetLightLumens = FMath::Lerp(A.StreetLightLumens, B.StreetLightLumens, Alpha);
	Out.StreetLightHaze = FMath::Lerp(A.StreetLightHaze, B.StreetLightHaze, Alpha);
	Out.PlazaLightLumens = FMath::Lerp(A.PlazaLightLumens, B.PlazaLightLumens, Alpha);
	Out.CanopyFillLumens = FMath::Lerp(A.CanopyFillLumens, B.CanopyFillLumens, Alpha);
	Out.FountainLightLumens = FMath::Lerp(A.FountainLightLumens, B.FountainLightLumens, Alpha);

	Out.WindFromAzimuthDeg = LerpAngle(A.WindFromAzimuthDeg, B.WindFromAzimuthDeg, Alpha);
	Out.WindSpeedMps = FMath::Lerp(A.WindSpeedMps, B.WindSpeedMps, Alpha);
	Out.WindGustAmplitude = FMath::Lerp(A.WindGustAmplitude, B.WindGustAmplitude, Alpha);
	Out.MoonVisibility = FMath::Lerp(A.MoonVisibility, B.MoonVisibility, Alpha);

	// Interpolate all 14 graded PostProcess parameters so mid-blend re-switching has zero color/bloom/exposure jump
	FPostProcessSettings& PP = Out.PostProcess;
	PP = B.PostProcess;
	PP.BloomIntensity = FMath::Lerp(A.PostProcess.BloomIntensity, B.PostProcess.BloomIntensity, Alpha);
	PP.LensFlareIntensity = FMath::Lerp(A.PostProcess.LensFlareIntensity, B.PostProcess.LensFlareIntensity, Alpha);
	PP.WhiteTemp = FMath::Lerp(A.PostProcess.WhiteTemp, B.PostProcess.WhiteTemp, Alpha);
	PP.ColorSaturation = FMath::Lerp(A.PostProcess.ColorSaturation, B.PostProcess.ColorSaturation, Alpha);
	PP.ColorContrast = FMath::Lerp(A.PostProcess.ColorContrast, B.PostProcess.ColorContrast, Alpha);
	PP.ColorGainShadows = FMath::Lerp(A.PostProcess.ColorGainShadows, B.PostProcess.ColorGainShadows, Alpha);
	PP.ColorGainHighlights = FMath::Lerp(A.PostProcess.ColorGainHighlights, B.PostProcess.ColorGainHighlights, Alpha);
	PP.ColorSaturationShadows = FMath::Lerp(A.PostProcess.ColorSaturationShadows, B.PostProcess.ColorSaturationShadows, Alpha);
	PP.FilmToe = FMath::Lerp(A.PostProcess.FilmToe, B.PostProcess.FilmToe, Alpha);
	PP.LocalExposureShadowContrastScale = FMath::Lerp(A.PostProcess.LocalExposureShadowContrastScale, B.PostProcess.LocalExposureShadowContrastScale, Alpha);
	PP.LocalExposureHighlightContrastScale = FMath::Lerp(A.PostProcess.LocalExposureHighlightContrastScale, B.PostProcess.LocalExposureHighlightContrastScale, Alpha);
	PP.VignetteIntensity = FMath::Lerp(A.PostProcess.VignetteIntensity, B.PostProcess.VignetteIntensity, Alpha);
	PP.FilmGrainIntensity = FMath::Lerp(A.PostProcess.FilmGrainIntensity, B.PostProcess.FilmGrainIntensity, Alpha);
	PP.SceneFringeIntensity = FMath::Lerp(A.PostProcess.SceneFringeIntensity, B.PostProcess.SceneFringeIntensity, Alpha);
	return Out;
}

void AUSCWeatherDirector::SetWeather(FName PresetName, float Seconds)
{
	const FUSCWeatherPreset* Preset = FindPreset(PresetName);
	if (Preset == nullptr)
	{
		UE_LOG(LogTemp, Warning, TEXT("USCWeatherDirector: no weather preset named %s"), *PresetName.ToString());
		return;
	}
	const bool bWasDynamic = bDynamicTimeOfDay;
	bDynamicTimeOfDay = false;
	TimeScaleMinutesPerSecond = 0.0f;
	Queued = NAME_None;

	const float ReqSeconds = Seconds < 0.0f ? BlendSeconds : Seconds;
	if (bBlending)
	{
		if (!bWasDynamic && Preset->Name == Target.Name && Seconds < 0.0f)
		{
			return;
		}
		const float T = (BlendDuration > KINDA_SMALL_NUMBER)
			? FMath::SmoothStep(0.0f, 1.0f, FMath::Clamp(BlendElapsed / BlendDuration, 0.0f, 1.0f))
			: 1.0f;
		Target = SnapshotBlendedPreset(Source, Target, T);
		if (PostVolume != nullptr)
		{
			PostVolume->Settings = Target.PostProcess;
			ApplyExposureToPostSettings(PostVolume->Settings, Target.ExposureEV100);
		}
		if (Incoming != nullptr)
		{
			Incoming->BlendWeight = 0.0f;
		}
		bBlending = false;
		StartBlend(*Preset, ReqSeconds);
		return;
	}
	if (bWasDynamic || Preset->Name != Target.Name || ReqSeconds <= KINDA_SMALL_NUMBER)
	{
		StartBlend(*Preset, ReqSeconds);
	}
}

void AUSCWeatherDirector::SetCelestialDateTime(int32 Year, int32 Month, int32 Day, float LocalHour, bool bEnableDynamicCycle)
{
	CelestialYear = Year;
	CelestialMonth = FMath::Clamp(Month, 1, 12);
	CelestialDay = FMath::Clamp(Day, 1, 31);
	CelestialLocalHour = FMath::Fmod(LocalHour, 24.0f);
	if (CelestialLocalHour < 0.0f) { CelestialLocalHour += 24.0f; }
	if (bEnableDynamicCycle)
	{
		bBlending = false;
		Queued = NAME_None;
		Incoming->BlendWeight = 0.0f;
		bDynamicTimeOfDay = true;
	}
	UpdateCelestialSystem(0.0f, /*bForceSkyRecapture=*/true);
}

void AUSCWeatherDirector::SetCelestialTimeScale(float GameMinutesPerRealSecond)
{
	TimeScaleMinutesPerSecond = FMath::Clamp(GameMinutesPerRealSecond, 0.0f, 720.0f);
	if (TimeScaleMinutesPerSecond > 0.0f)
	{
		bBlending = false;
		Queued = NAME_None;
		Incoming->BlendWeight = 0.0f;
		bDynamicTimeOfDay = true;
	}
}

void AUSCWeatherDirector::SetDynamicTimeOfDayEnabled(bool bEnabled)
{
	bDynamicTimeOfDay = bEnabled;
	if (bEnabled)
	{
		bBlending = false;
		Queued = NAME_None;
		Incoming->BlendWeight = 0.0f;
		UpdateCelestialSystem(0.0f, /*bForceSkyRecapture=*/true);
	}
}

float AUSCWeatherDirector::EvaluateSolarExposureEV100(float SunAltitudeDeg, float OvercastFactor)
{
	// Two strictly monotonic physical EV100 curves anchored to CAL-01 / WTH-01 Hangzhou baselines:
	//   Alt (deg):  -12.0   -4.5    0.0    6.5   40.0   65.0
	//   Clear EV:     5.2    6.5    9.0   11.2   13.1   13.5
	//   Overcast EV:  4.6    5.9    8.0    9.5   10.6   10.9
	static const float Alts[]        = { -12.0f, -4.5f, 0.0f,  6.5f, 40.0f, 65.0f };
	static const float ClearEvs[]    = {   5.2f,  6.5f, 9.0f, 11.2f, 13.1f, 13.5f };
	static const float OvercastEvs[] = {   4.6f,  5.9f, 8.0f,  9.5f, 10.6f, 10.9f };
	constexpr int32 N = UE_ARRAY_COUNT(Alts);

	auto EvalCurve = [&](const float (&Evs)[N]) -> float
	{
		if (SunAltitudeDeg <= Alts[0]) { return Evs[0]; }
		if (SunAltitudeDeg >= Alts[N - 1]) { return Evs[N - 1]; }
		for (int32 i = 0; i < N - 1; ++i)
		{
			if (SunAltitudeDeg <= Alts[i + 1])
			{
				const float T = FMath::SmoothStep(Alts[i], Alts[i + 1], SunAltitudeDeg);
				return FMath::Lerp(Evs[i], Evs[i + 1], T);
			}
		}
		return Evs[N - 1];
	};

	const float ClearEV = EvalCurve(ClearEvs);
	const float Overcast = FMath::Clamp(OvercastFactor, 0.0f, 1.0f);
	if (Overcast <= KINDA_SMALL_NUMBER)
	{
		return ClearEV;
	}
	return FMath::Lerp(ClearEV, EvalCurve(OvercastEvs), Overcast);
}

float AUSCWeatherDirector::EvaluateNightEmissiveScale(float ExposureEV100)
{
	// Single physical formula matching CAL-01 anchors: EV 6.4 -> 1.00, EV 5.2 -> 0.49, EV 4.6 -> 0.35.
	return FMath::Clamp(FMath::Pow(2.0f, (ExposureEV100 - 6.4f) * 0.85f), 0.30f, 1.0f);
}

float AUSCWeatherDirector::EvaluateLunarPhaseScale(float MoonIllumination)
{
	// Real lunar regolith opposition surge: Quarter Moon (0.50) delivers ~15-18% of Full Moon lux, not 50%.
	const float Illum = FMath::Clamp(MoonIllumination, 0.0f, 1.0f);
	return FMath::Lerp(0.03f, 1.0f, FMath::Pow(Illum, 2.6f));
}

void AUSCWeatherDirector::EvaluateCelestialShadowGates(
	float SunAltitudeDeg,
	float MoonAltitudeDeg,
	float MoonIllumination,
	float ClearVisibility,
	bool& OutSunDirectAndShadow,
	bool& OutMoonDirectAndShadow)
{
	// Strict identical direct + shadow threshold prevents ANY unshadowed horizon light-leak window,
	// and guarantees Sun and Moon never cast shadows simultaneously.
	OutSunDirectAndShadow = (SunAltitudeDeg > 0.1f) && (ClearVisibility > 0.20f);
	OutMoonDirectAndShadow = (!OutSunDirectAndShadow)
		&& (MoonAltitudeDeg > 1.0f)
		&& (MoonIllumination > 0.12f)
		&& (ClearVisibility > 0.25f);
}

void AUSCWeatherDirector::StartBlend(const FUSCWeatherPreset& To, float Seconds)
{
	Source = Target;
	Target = To;
	BlendElapsed = 0.0f;
	BlendDuration = Seconds;
	bBlending = true;
	Incoming->Settings = Target.PostProcess;
	ApplyExposureToPostSettings(Incoming->Settings, Target.ExposureEV100);
	if (GEngine != nullptr)
	{
		GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()), 4.0f, FColor::White,
			FString::Printf(TEXT("Weather: %s"), *Target.Name.ToString()));
	}
	if (BlendDuration <= KINDA_SMALL_NUMBER)
	{
		FinishBlend();
	}
}

void AUSCWeatherDirector::FinishBlend()
{
	ApplyBlend(1.0f, /*bForceSkyRecapture=*/true);
	if (PostVolume != nullptr)
	{
		PostVolume->Settings = Target.PostProcess;
		ApplyExposureToPostSettings(PostVolume->Settings, Target.ExposureEV100);
	}
	Incoming->BlendWeight = 0.0f;
	bBlending = false;
	if (FMath::Abs(Target.ExposureEV100 - Source.ExposureEV100) >= 3.0f || Source.bAtmosphereSunLight != Target.bAtmosphereSunLight)
	{
		TriggerLightingFlush(this, GetWorld(), SkyLight);
	}
	if (!Queued.IsNone())
	{
		const FName Next = Queued;
		Queued = NAME_None;
		SetWeather(Next, QueuedSeconds);
	}
}

void AUSCWeatherDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	static const FKey NumberKeys[] = { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five,
		EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
	if (const APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		for (int32 Index = 0; Index < Presets.Num() && Index < UE_ARRAY_COUNT(NumberKeys); ++Index)
		{
			if (Player->WasInputKeyJustPressed(NumberKeys[Index]))
			{
				SetWeather(Presets[Index].Name);
			}
		}
		if (Player->WasInputKeyJustPressed(EKeys::T))
		{
			if (bDynamicTimeOfDay && TimeScaleMinutesPerSecond > 0.0f)
			{
				TimeScaleMinutesPerSecond = 0.0f;
			}
			else
			{
				SetCelestialTimeScale(30.0f);
			}
			if (GEngine != nullptr)
			{
				GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()) + 1, 3.5f, FColor::Cyan,
					FString::Printf(TEXT("Celestial Clock: %04d-%02d-%02d %05.2fh (scale=%.1f min/s)"),
						CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour, TimeScaleMinutesPerSecond));
			}
		}
		if (Player->WasInputKeyJustPressed(EKeys::LeftBracket))
		{
			UUSCCelestialLibrary::AdvanceCalendarDateTime(CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour, -1.0);
			SetCelestialDateTime(CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour, true);
		}
		if (Player->WasInputKeyJustPressed(EKeys::RightBracket))
		{
			UUSCCelestialLibrary::AdvanceCalendarDateTime(CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour, 1.0);
			SetCelestialDateTime(CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour, true);
		}
	}

	if (LastTimeCommandSeq != GTimeCmdSeq)
	{
		LastTimeCommandSeq = GTimeCmdSeq;
		switch (GTimeCmdType)
		{
		case ETimeCmdType::SetHour:
			SetCelestialDateTime(CelestialYear, CelestialMonth, CelestialDay, GTimeCmdHour, true);
			break;
		case ETimeCmdType::SetDateHour:
			SetCelestialDateTime(GTimeCmdYear, GTimeCmdMonth, GTimeCmdDay, GTimeCmdHour, true);
			break;
		case ETimeCmdType::SetScale:
			SetCelestialTimeScale(GTimeCmdScale);
			break;
		case ETimeCmdType::PresetMode:
			SetDynamicTimeOfDayEnabled(false);
			break;
		default:
			break;
		}
	}

	if (LastExposureLockSeq != GExposureLockCmdSeq)
	{
		LastExposureLockSeq = GExposureLockCmdSeq;
		bLockExposureForCalibration = GExposureLockCmdValue;
		if (PostVolume != nullptr)
		{
			ApplyExposureToPostSettings(PostVolume->Settings, CurrentExposureEV100);
		}
	}

	if (bBlending && !bDynamicTimeOfDay)
	{
		const float PrevAlpha = (BlendDuration > KINDA_SMALL_NUMBER)
			? FMath::SmoothStep(0.0f, 1.0f, BlendElapsed / BlendDuration)
			: 1.0f;
		BlendElapsed += DeltaSeconds;
		if (BlendElapsed >= BlendDuration)
		{
			FinishBlend();
		}
		else
		{
			const float NewAlpha = FMath::SmoothStep(0.0f, 1.0f, BlendElapsed / BlendDuration);
			const bool bCrossedMidpoint = (PrevAlpha < 0.5f && NewAlpha >= 0.5f);
			const bool bBigLightingShift = (FMath::Abs(Target.ExposureEV100 - Source.ExposureEV100) >= 3.0f)
				|| (Source.bAtmosphereSunLight != Target.bAtmosphereSunLight);
			ApplyBlend(NewAlpha, /*bForceSkyRecapture=*/(bCrossedMidpoint && bBigLightingShift));
			if (bCrossedMidpoint && bBigLightingShift)
			{
				TriggerLightingFlush(this, GetWorld(), SkyLight);
			}
		}
	}

	if (bDynamicTimeOfDay)
	{
		UpdateCelestialSystem(DeltaSeconds, /*bForceSkyRecapture=*/false);
	}

	StepLightingFlush(this, GetWorld(), SkyLight);

	const bool bOverrideChanged = (LastWindOverrideSeq != GWindOverrideSeq);
	LastWindOverrideSeq = GWindOverrideSeq;
	UpdateUnifiedWind(DeltaSeconds, /*bSnapWetness=*/bOverrideChanged);
}

void AUSCWeatherDirector::StepRainAndWindIntegration(
	FVector& InOutRainAdvectionCm,
	double& InOutFoliageWindPhase,
	const FVector2D& InInstantWindXYMps,
	float InstantSpeedMps,
	float DeltaSeconds)
{
	const double Dt = FMath::Clamp(static_cast<double>(DeltaSeconds), 0.0, 0.1);
	if (Dt <= 0.0)
	{
		return;
	}

	InOutRainAdvectionCm.X = WrapPositive(
		InOutRainAdvectionCm.X + static_cast<double>(InInstantWindXYMps.X) * RainHorizontalCmPerMps * Dt,
		RainAdvectionWrapCm);
	InOutRainAdvectionCm.Y = WrapPositive(
		InOutRainAdvectionCm.Y + static_cast<double>(InInstantWindXYMps.Y) * RainHorizontalCmPerMps * Dt,
		RainAdvectionWrapCm);
	InOutRainAdvectionCm.Z = WrapPositive(
		InOutRainAdvectionCm.Z - RainBaseFallSpeedCmPerSec * Dt,
		RainAdvectionWrapCm);

	const double EffSpeed = FMath::Clamp(static_cast<double>(InstantSpeedMps), 0.0, 18.0);
	InOutFoliageWindPhase = WrapPositive(
		InOutFoliageWindPhase + (1.35 + EffSpeed * 0.14) * Dt,
		FoliagePhaseWrapRad);
}

void AUSCWeatherDirector::UpdateUnifiedWind(float DeltaSeconds, bool bSnapWetness, bool bSnapRunoff)
{
	const float ClampedDt = FMath::Clamp(DeltaSeconds, 0.0f, 0.25f);
	WindTimeSec += ClampedDt;

	CurrentDripRateHz = StepDripClock(AccumulatedDripPhase, CurrentDripRunoff, CurrentRainIntensity, ClampedDt, bSnapRunoff);

	const float AzimuthDeg = GWindOverrideActive ? GWindOverrideFromAzimuthDeg : CurrentWindAzimuthDeg;
	const float BaseSpeed = GWindOverrideActive ? GWindOverrideSpeedMps : CurrentWindSpeedMps;
	const float GustAmp = GWindOverrideActive ? GWindOverrideGustAmp : CurrentWindGustAmp;

	// Compass azimuth A = direction wind ARRIVES FROM -> wind BLOWS TOWARD (-sin(A) East, -cos(A) North)
	// In UE world coords (+X East, -Y North): BlowDirUE = (-sin(A), +cos(A), 0)
	const float Rad = FMath::DegreesToRadians(AzimuthDeg);
	const FVector2D BlowDir(-FMath::Sin(Rad), FMath::Cos(Rad));

	const float GustWave = GustAmp * (0.62f * FMath::Sin(WindTimeSec * 0.71f) + 0.38f * FMath::Sin(WindTimeSec * 1.83f + 1.4f));
	const float InstantSpeed = FMath::Max(0.0f, BaseSpeed + GustWave * 0.85f);
	InstantWindXYMps = BlowDir * InstantSpeed;

	StepRainAndWindIntegration(
		AccumulatedRainAdvectionCm,
		AccumulatedFoliageWindPhase,
		InstantWindXYMps,
		InstantSpeed,
		ClampedDt);

	const FVector2D SustainedTarget = BlowDir * BaseSpeed;
	if (bSnapWetness || DeltaSeconds <= KINDA_SMALL_NUMBER)
	{
		WetnessWindXYMps = SustainedTarget;
	}
	else
	{
		const float Alpha = 1.0f - FMath::Exp(-DeltaSeconds / 10.0f);
		WetnessWindXYMps = FMath::Lerp(WetnessWindXYMps, SustainedTarget, Alpha);
	}

	if (const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		FVector CamLoc;
		FRotator CamRot;
		PC->GetPlayerViewPoint(CamLoc, CamRot);
		if (bHasPrevCamLoc && DeltaSeconds > KINDA_SMALL_NUMBER)
		{
			const FVector RawVel = (CamLoc - PrevCameraLocCm) / DeltaSeconds;
			const FVector ClampedVel = (RawVel.SizeSquared() > 2500.0f * 2500.0f) ? FVector::ZeroVector : RawVel;
			const float VelAlpha = 1.0f - FMath::Exp(-DeltaSeconds * 12.0f);
			SmoothedCamVelCm = FMath::Lerp(SmoothedCamVelCm, ClampedVel, VelAlpha);
		}
		PrevCameraLocCm = CamLoc;
		bHasPrevCamLoc = true;
	}
	else
	{
		SmoothedCamVelCm = FVector::ZeroVector;
	}

	if (UWorld* World = GetWorld())
	{
		if (UDynamicWindSubsystem* WindSys = World->GetSubsystem<UDynamicWindSubsystem>())
		{
			FDynamicWindParameters Params;
			Params.WindDirection = FVector(BlowDir.X, BlowDir.Y, 0.0f);
			Params.WindSpeed = InstantSpeed;
			Params.WindAmplitude = FMath::Max(0.15f, GustAmp);
			Params.MinFlutterFrequency = 0.6f;
			Params.MaxFlutterFrequency = 8.0f;
			Params.FlutterWindRampStart = 2.0f;
			Params.FlutterWindRampEnd = 14.0f;
			Params.FlutterFrequencyScaleStart = 0.35f;
			Params.FlutterFrequencyScaleEnd = 1.0f;
			Params.FlutterAmplitudeScaleStart = 0.75f;
			Params.FlutterAmplitudeScaleEnd = 1.15f;
			WindSys->UpdateWindParameters(Params);
		}
	}

	if (WindRainCollection != nullptr)
	{
		UKismetMaterialLibrary::SetVectorParameterValue(
			this, WindRainCollection, TEXT("InstantWind"),
			FLinearColor(InstantWindXYMps.X, InstantWindXYMps.Y, InstantSpeed, GustAmp));
		UKismetMaterialLibrary::SetVectorParameterValue(
			this, WindRainCollection, TEXT("WetnessWind"),
			FLinearColor(WetnessWindXYMps.X, WetnessWindXYMps.Y, WetnessWindXYMps.Size(), 1.0f));
		UKismetMaterialLibrary::SetVectorParameterValue(
			this, WindRainCollection, TEXT("CameraVelocity"),
			FLinearColor(SmoothedCamVelCm.X, SmoothedCamVelCm.Y, SmoothedCamVelCm.Z, 0.0f));
		UKismetMaterialLibrary::SetVectorParameterValue(
			this, WindRainCollection, TEXT("RainAdvectionOffset"),
			FLinearColor(
				static_cast<float>(AccumulatedRainAdvectionCm.X),
				static_cast<float>(AccumulatedRainAdvectionCm.Y),
				static_cast<float>(AccumulatedRainAdvectionCm.Z),
				static_cast<float>(AccumulatedFoliageWindPhase)));
		UKismetMaterialLibrary::SetScalarParameterValue(
			this, WindRainCollection, TEXT("FoliageWindPhase"),
			static_cast<float>(AccumulatedFoliageWindPhase));
		UKismetMaterialLibrary::SetScalarParameterValue(
			this, WindRainCollection, TEXT("RainStreakDensity"),
			GetEffectiveRainStreakDensity());
		UKismetMaterialLibrary::SetVectorParameterValue(
			this, WindRainCollection, TEXT("DripClock"),
			FLinearColor(static_cast<float>(AccumulatedDripPhase), CurrentDripRateHz, CurrentDripRunoff, 0.0f));
	}

	UUSCPuddleFieldLibrary::SetRuntimeWetnessWindXY(WetnessWindXYMps.X, WetnessWindXYMps.Y);
}

void AUSCWeatherDirector::ApplyBlend(float Alpha, bool bForceSkyRecapture)
{
	const FUSCWeatherPreset& A = Source;
	const FUSCWeatherPreset& B = Target;
	const FUSCWeatherPreset& Nearer = Alpha < 0.5f ? A : B;

	bool bSunDirectActive = false;
	if (KeyLight != nullptr)
	{
		float Azimuth, Elevation, Lux;
		bool bDirect;
		if (A.SunLux >= SunLikeLux && B.SunLux >= SunLikeLux)
		{
			Azimuth = LerpAngle(A.SunFromAzimuthDeg, B.SunFromAzimuthDeg, Alpha);
			Elevation = FMath::Lerp(A.SunElevationDeg, B.SunElevationDeg, Alpha);
			Lux = LerpLog(A.SunLux, B.SunLux, Alpha);
			bDirect = (Elevation > 0.1f) && (Nearer.bSunDirect || A.bSunDirect != B.bSunDirect);
		}
		else
		{
			Azimuth = Nearer.SunFromAzimuthDeg;
			Elevation = Nearer.SunElevationDeg;
			Lux = Alpha < 0.5f ? LerpLog(A.SunLux, DarkLux, Alpha * 2.0f) : LerpLog(DarkLux, B.SunLux, Alpha * 2.0f - 1.0f);
			bDirect = Nearer.bSunDirect && (Elevation > 0.1f);
		}
		bSunDirectActive = bDirect;
		KeyLight->SetActorRotation(UUSCCelestialLibrary::CompassAzimuthElevationToLightRotation(Azimuth, Elevation));
		if (UDirectionalLightComponent* Light = Cast<UDirectionalLightComponent>(KeyLight->GetLightComponent()))
		{
			Light->SetIntensity(Lux);
			Light->SetLightColor(FMath::Lerp(A.SunColor, B.SunColor, Alpha));
			Light->SetLightSourceAngle(FMath::Lerp(A.SunSourceAngleDeg, B.SunSourceAngleDeg, Alpha));
			Light->SetAtmosphereSunLight(Nearer.bAtmosphereSunLight);
			Light->SetAtmosphereSunLightIndex(0);
			Light->SetForwardShadingPriority(1);
			Light->SetAtmosphereSunDiskColorScale(Nearer.bAtmosphereSunLight ? FLinearColor::White : FLinearColor::Black);
			Light->SetVolumetricScatteringIntensity(FMath::Lerp(A.SunVolumetricScattering, B.SunVolumetricScattering, Alpha));
			// Keep cast_shadows strictly synced with direct lighting (zero unshadowed horizon leak).
			Light->SetCastShadows(bDirect);
			Light->SetLightingChannels(bDirect, false, false);
			Light->SetIndirectLightingIntensity(bDirect ? 1.0f : 0.0f);
			Light->SetAffectGlobalIllumination(bDirect);
		}
	}

	if (Atmosphere != nullptr)
	{
		USkyAtmosphereComponent* Air = Atmosphere->GetComponent();
		Air->SetMieScatteringScale(FMath::Lerp(A.MieScatteringScale, B.MieScatteringScale, Alpha));
		Air->SetRayleighScatteringScale(FMath::Lerp(A.RayleighScatteringScale, B.RayleighScatteringScale, Alpha));
		Air->SetSkyLuminanceFactor(FMath::Lerp(A.SkyLuminanceFactor, B.SkyLuminanceFactor, Alpha));
	}

	if (Fog != nullptr)
	{
		UExponentialHeightFogComponent* HeightFog = Fog->GetComponent();
		HeightFog->SetFogDensity(FMath::Lerp(A.FogDensity, B.FogDensity, Alpha));
		HeightFog->SetFogHeightFalloff(FMath::Lerp(A.FogHeightFalloff, B.FogHeightFalloff, Alpha));
		HeightFog->SetStartDistance(FMath::Lerp(A.FogStartDistanceCm, B.FogStartDistanceCm, Alpha));
		HeightFog->SetFogMaxOpacity(FMath::Lerp(A.FogMaxOpacity, B.FogMaxOpacity, Alpha));
		HeightFog->SetFogInscatteringColor(FLinearColor(
			LerpFogLuminance(A.FogInscattering.R, B.FogInscattering.R, Alpha),
			LerpFogLuminance(A.FogInscattering.G, B.FogInscattering.G, Alpha),
			LerpFogLuminance(A.FogInscattering.B, B.FogInscattering.B, Alpha)));
		HeightFog->SetVolumetricFog(Nearer.bVolumetricFog);
		HeightFog->SetVolumetricFogExtinctionScale(FMath::Lerp(A.FogExtinctionScale, B.FogExtinctionScale, Alpha));
		HeightFog->SetVolumetricFogAlbedo(FMath::Lerp(A.FogAlbedo, B.FogAlbedo, Alpha).ToFColor(false));
	}

	if (Clouds != nullptr)
	{
		Clouds->SetActorHiddenInGame(!Nearer.bClouds);
		if (UVolumetricCloudComponent* Cloud = Clouds->FindComponentByClass<UVolumetricCloudComponent>())
		{
			Cloud->SetVisibility(Nearer.bClouds);
		}
	}

	if (SkyLight != nullptr)
	{
		USkyLightComponent* SkyComp = SkyLight->GetLightComponent();
		SkyComp->SetIntensity(FMath::Lerp(A.SkyLightIntensity, B.SkyLightIntensity, Alpha));
		SkyComp->SetLowerHemisphereColor(FMath::Lerp(A.LowerHemisphereColor, B.LowerHemisphereColor, Alpha));
		if (bForceSkyRecapture)
		{
			SkyComp->RecaptureSky();
		}
	}

	if (Incoming != nullptr)
	{
		Incoming->BlendWeight = Alpha;
	}

	ApplyLocalLightsState(
		FMath::Lerp(A.StreetLightLumens, B.StreetLightLumens, Alpha),
		FMath::Lerp(A.StreetLightHaze, B.StreetLightHaze, Alpha),
		FMath::Lerp(A.PlazaLightLumens, B.PlazaLightLumens, Alpha),
		FMath::Lerp(A.CanopyFillLumens, B.CanopyFillLumens, Alpha),
		FMath::Lerp(A.FountainLightLumens, B.FountainLightLumens, Alpha));

	CurrentWetness = FMath::Lerp(A.Wetness, B.Wetness, Alpha);
	CurrentRainIntensity = FMath::Lerp(A.RainIntensity, B.RainIntensity, Alpha);
	CurrentRainStreakDensity = FMath::Lerp(A.RainStreakDensity, B.RainStreakDensity, Alpha);
	CurrentNightLights = FMath::Lerp(A.NightLights, B.NightLights, Alpha);
	CurrentExposureEV100 = FMath::Lerp(A.ExposureEV100, B.ExposureEV100, Alpha);
	CurrentNightEmissiveScale = LerpLog(A.NightEmissiveScale, B.NightEmissiveScale, Alpha);
	CurrentWindAzimuthDeg = LerpAngle(A.WindFromAzimuthDeg, B.WindFromAzimuthDeg, Alpha);
	CurrentWindSpeedMps = FMath::Lerp(A.WindSpeedMps, B.WindSpeedMps, Alpha);
	CurrentWindGustAmp = FMath::Lerp(A.WindGustAmplitude, B.WindGustAmplitude, Alpha);

	if (Collection != nullptr)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Wetness"), CurrentWetness);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("RainIntensity"), CurrentRainIntensity);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("NightLights"), CurrentNightLights);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("NightEmissiveScale"), CurrentNightEmissiveScale);
	}

	if (!bDynamicTimeOfDay)
	{
		const float MoonVis = FMath::Lerp(A.MoonVisibility, B.MoonVisibility, Alpha);
		CelestialYear = Nearer.AnchorYear;
		CelestialMonth = Nearer.AnchorMonth;
		CelestialDay = Nearer.AnchorDay;
		CelestialLocalHour = Nearer.AnchorLocalHour;
		CurrentCelestialState = UUSCCelestialLibrary::ComputeCelestialState(
			CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour,
			LatitudeDeg, LongitudeDeg, TimezoneOffsetHours);
		ApplyMoonAndCelestialMPC(CurrentCelestialState, bSunDirectActive, MoonVis, /*bAllowMoonDirect=*/(!bSunDirectActive && MoonVis > 0.25f));
	}
}

void AUSCWeatherDirector::UpdateCelestialSystem(float DeltaSeconds, bool bForceSkyRecapture)
{
	if (bDynamicTimeOfDay && TimeScaleMinutesPerSecond > 0.0f && DeltaSeconds > 0.0f)
	{
		const double DeltaHours = (static_cast<double>(TimeScaleMinutesPerSecond) * static_cast<double>(DeltaSeconds)) / 60.0;
		UUSCCelestialLibrary::AdvanceCalendarDateTime(CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour, DeltaHours);
	}

	CurrentCelestialState = UUSCCelestialLibrary::ComputeCelestialState(
		CelestialYear, CelestialMonth, CelestialDay, CelestialLocalHour,
		LatitudeDeg, LongitudeDeg, TimezoneOffsetHours);

	if (bDynamicTimeOfDay)
	{
		ApplyDynamicCelestialLighting(CurrentCelestialState, bForceSkyRecapture);
	}
	else
	{
		const bool bSunDirectNow = Target.bSunDirect && (Target.SunElevationDeg > 0.1f);
		ApplyMoonAndCelestialMPC(CurrentCelestialState, bSunDirectNow, Target.MoonVisibility, /*bAllowMoonDirect=*/(!bSunDirectNow && Target.MoonVisibility > 0.25f));
	}
}

void AUSCWeatherDirector::ApplyMoonAndCelestialMPC(
	const FUSCCelestialState& State,
	bool bSunDirectActive,
	float MoonVisibility,
	bool bAllowMoonDirect)
{
	const float Vis = FMath::Clamp(MoonVisibility, 0.0f, 1.0f);
	const float MoonAlt = State.Moon.AltitudeDeg;
	const float SunAlt = State.Sun.AltitudeDeg;

	// Identical direct & shadow gate (zero unshadowed horizon leak, strictly mutually exclusive with Sun).
	bool bIgnoredSun = false;
	bool bMoonDirectAndShadow = false;
	EvaluateCelestialShadowGates(
		bSunDirectActive ? 10.0f : -10.0f,
		MoonAlt,
		State.MoonIllumination,
		bAllowMoonDirect ? Vis : 0.0f,
		bIgnoredSun,
		bMoonDirectAndShadow);

	if (MoonLight != nullptr)
	{
		MoonLight->SetActorRotation(State.Moon.LightRotationUE);
		if (UDirectionalLightComponent* MoonComp = Cast<UDirectionalLightComponent>(MoonLight->GetLightComponent()))
		{
			// ElevFade starts at 0.0 right at the +1.0 deg gate so moonrise has zero pop.
			const float ElevFade = FMath::SmoothStep(1.0f, 14.0f, MoonAlt);
			const float PhaseScale = EvaluateLunarPhaseScale(State.MoonIllumination);
			const float MoonLux = bMoonDirectAndShadow ? (0.34f * PhaseScale * ElevFade * Vis) : 0.001f;
			const FLinearColor HorizonTint(0.96f, 0.82f, 0.64f, 1.0f);
			const FLinearColor HighMoonTint(0.76f, 0.86f, 1.0f, 1.0f);
			const FLinearColor MoonCol = FMath::Lerp(HorizonTint, HighMoonTint, FMath::SmoothStep(1.0f, 16.0f, MoonAlt));

			MoonComp->SetAtmosphereSunLight(true);
			MoonComp->SetAtmosphereSunLightIndex(1);
			MoonComp->SetForwardShadingPriority(0);
			MoonComp->SetAtmosphereSunDiskColorScale(FLinearColor::Black);
			MoonComp->SetIntensity(FMath::Max(MoonLux, 0.001f));
			MoonComp->SetLightColor(MoonCol);
			// Soft humid-urban moonlight shadow penumbra (~2.0 deg) instead of harsh razor edges.
			MoonComp->SetLightSourceAngle(2.0f);
			MoonComp->SetVolumetricScatteringIntensity(bMoonDirectAndShadow ? (0.12f * PhaseScale * ElevFade) : 0.0f);
			MoonComp->SetCastShadows(bMoonDirectAndShadow);
			MoonComp->SetLightingChannels(bMoonDirectAndShadow, false, false);
			MoonComp->SetAffectGlobalIllumination(bMoonDirectAndShadow);
			MoonComp->SetIndirectLightingIntensity(bMoonDirectAndShadow ? 0.65f : 0.0f);
		}
	}

	if (CelestialCollection != nullptr)
	{
		const float DiskVis = Vis * FMath::SmoothStep(-1.2f, 1.2f, MoonAlt);
		const float StarVis = Vis * FMath::SmoothStep(-3.5f, -10.5f, SunAlt);
		UKismetMaterialLibrary::SetScalarParameterValue(this, CelestialCollection, TEXT("MoonDiskVisibility"), DiskVis);
		UKismetMaterialLibrary::SetScalarParameterValue(this, CelestialCollection, TEXT("StarVisibility"), StarVis);
		UKismetMaterialLibrary::SetScalarParameterValue(this, CelestialCollection, TEXT("MoonIllumination"), State.MoonIllumination);
		UKismetMaterialLibrary::SetScalarParameterValue(this, CelestialCollection, TEXT("UrbanSkyglow"), FMath::Clamp(UrbanSkyglow, 0.0f, 2.0f));
	}
}

void AUSCWeatherDirector::ApplyDynamicCelestialLighting(
	const FUSCCelestialState& State,
	bool bForceSkyRecapture)
{
	const float SunAlt = State.Sun.AltitudeDeg;
	// Orthogonal Time x Weather: preserve active preset's overcast/rain/wetness/wind state during 24h cycle!
	const float ActiveRain = FMath::Clamp(Target.RainIntensity, 0.0f, 1.0f);
	const float ActiveWetness = FMath::Clamp(Target.Wetness, 0.0f, 1.0f);
	const float Overcast = FMath::Clamp(FMath::Max(ActiveRain, Target.bAtmosphereSunLight ? 0.0f : 0.85f), 0.0f, 1.0f);
	const float EffClearVis = FMath::Clamp(ClearSkyVisibility * (1.0f - Overcast * 0.95f), 0.0f, 1.0f);

	bool bSunClearDirect = false;
	bool bMoonClearDirect = false;
	EvaluateCelestialShadowGates(SunAlt, State.Moon.AltitudeDeg, State.MoonIllumination, EffClearVis, bSunClearDirect, bMoonClearDirect);

	const float TNightToBlue  = FMath::SmoothStep(-12.0f, -4.5f, SunAlt);
	const float TBlueToSunset = FMath::SmoothStep(-4.5f, 0.0f, SunAlt);
	const float TSunsetToGold = FMath::SmoothStep(0.0f, 6.5f, SunAlt);
	const float TGoldToDay    = FMath::SmoothStep(6.5f, 35.0f, SunAlt);

	// 1. Primary Sun / Overcast-Cloud Key DirectionalLight (Index = 0, Priority = 1)
	const bool bOvercastMode = (EffClearVis <= 0.20f);
	bool bKeyDirectActive = bSunClearDirect;

	if (KeyLight != nullptr)
	{
		if (UDirectionalLightComponent* SunComp = Cast<UDirectionalLightComponent>(KeyLight->GetLightComponent()))
		{
			SunComp->SetAtmosphereSunLightIndex(0);
			SunComp->SetForwardShadingPriority(1);

			if (!bOvercastMode)
			{
				const float SunAtmoLux = 100000.0f * FMath::SmoothStep(-15.0f, -8.5f, SunAlt);
				KeyLight->SetActorRotation(State.Sun.LightRotationUE);
				SunComp->SetAtmosphereSunLight(true);
				SunComp->SetAtmosphereSunDiskColorScale((SunAlt > -0.8f) ? FLinearColor::White : FLinearColor::Black);
				SunComp->SetIntensity(FMath::Max(SunAtmoLux, 0.001f));
				SunComp->SetLightColor(FLinearColor(1.0f, 0.985f, 0.96f, 1.0f));
				SunComp->SetLightSourceAngle(FMath::Lerp(0.85f, 0.55f, FMath::SmoothStep(0.0f, 20.0f, SunAlt)));
				SunComp->SetVolumetricScatteringIntensity(bSunClearDirect ? FMath::Lerp(0.14f, 0.24f, TGoldToDay) : 0.0f);
				SunComp->SetCastShadows(bSunClearDirect);
				SunComp->SetLightingChannels(bSunClearDirect, false, false);
				SunComp->SetAffectGlobalIllumination(bSunClearDirect);
				SunComp->SetIndirectLightingIntensity(bSunClearDirect ? 1.0f : 0.0f);
			}
			else
			{
				// Orthogonal overcast/rain 24h cycle: soft broad sky fill from real Sun direction in day,
				// transitioning cleanly to soft urban rain-cloud bounce overhead at night.
				const float DayCloudT = FMath::SmoothStep(-1.5f, 22.0f, SunAlt);
				const float EffAlt = FMath::Lerp(62.0f, FMath::Max(SunAlt, 25.0f), DayCloudT);
				const float EffAz = (DayCloudT > 0.1f) ? State.Sun.AzimuthDeg : 145.0f;
				const float CloudLux = FMath::Lerp(0.42f, 920.0f, DayCloudT);
				const FLinearColor CloudCol = FMath::Lerp(
					FLinearColor(0.76f, 0.79f, 0.86f, 1.0f),
					FLinearColor(0.92f, 0.95f, 1.0f, 1.0f),
					DayCloudT);
				bKeyDirectActive = true;
				KeyLight->SetActorRotation(UUSCCelestialLibrary::CompassAzimuthElevationToLightRotation(EffAz, EffAlt));
				SunComp->SetAtmosphereSunLight(false);
				SunComp->SetAtmosphereSunDiskColorScale(FLinearColor::Black);
				SunComp->SetIntensity(CloudLux);
				SunComp->SetLightColor(CloudCol);
				SunComp->SetLightSourceAngle(FMath::Lerp(24.0f, 18.0f, DayCloudT));
				SunComp->SetVolumetricScatteringIntensity(FMath::Lerp(0.10f, 0.32f, DayCloudT));
				SunComp->SetCastShadows(true);
				SunComp->SetLightingChannels(true, false, false);
				SunComp->SetAffectGlobalIllumination(true);
				SunComp->SetIndirectLightingIntensity(1.0f);
			}
		}
	}

	// 2. Moon DirectionalLight (Index = 1, strictly mutually exclusive with Sun) + Celestial MPC
	ApplyMoonAndCelestialMPC(State, bKeyDirectActive, EffClearVis, /*bAllowMoonDirect=*/!bOvercastMode);

	// 3. Physical SkyAtmosphere (Jiangnan humid Mie profile; native aerial perspective drives clear-sky HeightFog!)
	const float GoldenBell = FMath::SmoothStep(-3.5f, 5.5f, SunAlt) * (1.0f - FMath::SmoothStep(10.0f, 28.0f, SunAlt));
	const float MieScale = FMath::Lerp(FMath::Lerp(0.0065f, 0.0155f, GoldenBell), 0.004f, Overcast);

	FLinearColor SkyLum(0.32f, 0.46f, 0.68f, 1.0f);
	SkyLum = FMath::Lerp(SkyLum, FLinearColor(0.38f, 0.80f, 1.0f, 1.0f), TNightToBlue);
	SkyLum = FMath::Lerp(SkyLum, FLinearColor(0.96f, 0.90f, 0.96f, 1.0f), TBlueToSunset);
	SkyLum = FMath::Lerp(SkyLum, FLinearColor(1.0f, 0.98f, 1.0f, 1.0f), TSunsetToGold);
	SkyLum = FMath::Lerp(SkyLum, FLinearColor::White, FMath::Max(TGoldToDay, Overcast));

	if (Atmosphere != nullptr)
	{
		USkyAtmosphereComponent* Air = Atmosphere->GetComponent();
		Air->SetMieScatteringScale(MieScale);
		Air->SetRayleighScatteringScale(0.0331f);
		Air->SetSkyLuminanceFactor(SkyLum);
	}

	// Clear sky uses 0.0 daytime FogInscattering so UE 5.9 SkyAtmosphere natively colors HeightFog!
	// Only deep twilight/night haze (0.18..0.32 nits) or overcast cloud-deck glow contributes direct fog luminance.
	const float NightHazeWeight = 1.0f - FMath::SmoothStep(-5.5f, -1.5f, SunAlt);
	const FLinearColor ClearFogIn = FLinearColor(0.18f, 0.24f, 0.34f, 1.0f) * NightHazeWeight;
	const float OvercastDayT = FMath::SmoothStep(-5.0f, 18.0f, SunAlt);
	const FLinearColor OvercastFogIn = FMath::Lerp(
		FLinearColor(0.55f, 0.45f, 0.40f, 1.0f),
		FLinearColor(2150.0f, 2300.0f, 2550.0f, 1.0f),
		OvercastDayT);
	const FLinearColor FogIn = FMath::Lerp(ClearFogIn, OvercastFogIn, Overcast);

	if (Fog != nullptr)
	{
		UExponentialHeightFogComponent* HeightFog = Fog->GetComponent();
		// Clear air still dims distant lights: about 85% left at 300 m by day, 70% at night (rain night is 45%).
		// Same numbers as clear_afternoon / golden_hour / twilight in weather_presets.json.
		const float ClearDensity = FMath::Lerp(FMath::Lerp(0.010f, 0.008f, TGoldToDay), 0.016f, NightHazeWeight);
		const float OvercastDensity = FMath::Lerp(0.0085f, 0.0115f, OvercastDayT);
		HeightFog->SetFogDensity(FMath::Lerp(ClearDensity, OvercastDensity, Overcast));
		HeightFog->SetFogHeightFalloff(FMath::Lerp(0.10f, 0.036f, Overcast));
		HeightFog->SetFogInscatteringColor(FogIn);
	}

	if (SkyLight != nullptr)
	{
		USkyLightComponent* SkyComp = SkyLight->GetLightComponent();
		// Physical ~1.0-1.15 SkyLight preserves crisp daylight street shadow contrast without milky flattening.
		const float ClearSkyInt = FMath::Lerp(0.95f, 1.12f, TSunsetToGold);
		const float OvercastSkyInt = FMath::Lerp(0.92f, 1.25f, OvercastDayT);
		SkyComp->SetIntensity(FMath::Lerp(ClearSkyInt, OvercastSkyInt, Overcast));
		const FLinearColor LowerHemi = FMath::Lerp(
			FLinearColor(0.045f, 0.035f, 0.025f, 1.0f),
			FLinearColor(0.052f, 0.050f, 0.048f, 1.0f),
			TSunsetToGold);
		SkyComp->SetLowerHemisphereColor(LowerHemi);

		// Real-Time Capture updates every frame on GPU; only force a recapture on instant time jumps.
		if (bForceSkyRecapture)
		{
			SkyComp->RecaptureSky();
		}
	}

	if (Clouds != nullptr)
	{
		const bool bShowClouds = (!bOvercastMode) && (EffClearVis > 0.25f);
		Clouds->SetActorHiddenInGame(!bShowClouds);
		if (UVolumetricCloudComponent* Cloud = Clouds->FindComponentByClass<UVolumetricCloudComponent>())
		{
			Cloud->SetVisibility(bShowClouds);
		}
	}

	// 4. Physical Exposure EV100 & unified White Balance / Bloom
	CurrentExposureEV100 = EvaluateSolarExposureEV100(SunAlt, Overcast);
	if (PostVolume != nullptr)
	{
		ApplyExposureToPostSettings(PostVolume->Settings, CurrentExposureEV100);
		PostVolume->Settings.bOverride_WhiteTemp = true;
		PostVolume->Settings.WhiteTemp = FMath::Lerp(6350.0f, 6100.0f, TSunsetToGold);
		PostVolume->Settings.bOverride_BloomIntensity = true;
		PostVolume->Settings.BloomIntensity = FMath::Lerp(0.72f, 0.48f, TGoldToDay);
	}

	// 5. Seamless Automatic NightLights, 1-line Exposure-Compensated NightEmissiveScale & Streamed Local Lights
	CurrentNightLights = State.NightFactor;
	CurrentNightEmissiveScale = EvaluateNightEmissiveScale(CurrentExposureEV100);
	CurrentWetness = ActiveWetness;
	CurrentRainIntensity = ActiveRain;
	CurrentRainStreakDensity = FMath::Clamp(Target.RainStreakDensity, 0.0f, 2.0f);

	const float StreetBoost = FMath::Lerp(1.0f, 1.2f, Overcast);
	ApplyLocalLightsState(
		14500.0f * StreetBoost * CurrentNightLights,
		0.82f * CurrentNightLights,
		8000.0f * CurrentNightLights,
		5000.0f * CurrentNightLights,
		9500.0f * CurrentNightLights);

	if (Collection != nullptr)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("Wetness"), CurrentWetness);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("RainIntensity"), CurrentRainIntensity);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("NightLights"), CurrentNightLights);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Collection, TEXT("NightEmissiveScale"), CurrentNightEmissiveScale);
	}
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FUSCRainAdvectionIntegrationTest,
	"USC.Weather.RainAdvectionIntegration",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUSCRainAdvectionIntegrationTest::RunTest(const FString& Parameters)
{
	const float Rad = FMath::DegreesToRadians(205.0f);
	const FVector2D BlowDir(-FMath::Sin(Rad), FMath::Cos(Rad));

	FVector Advection = FVector::ZeroVector;
	double FoliagePhase = 0.0;
	const float Dt = 1.0f / 60.0f;

	double MaxLateralSpeedCm = 0.0;
	int32 ReversalSteps = 0;

	for (int32 Step = 0; Step < 120 * 60; ++Step)
	{
		const float TimeSec = Step * Dt;
		const float GustWave = 1.8f * (0.62f * FMath::Sin(TimeSec * 0.71f) + 0.38f * FMath::Sin(TimeSec * 1.83f + 1.4f));
		const float InstantSpeed = FMath::Max(0.0f, 9.5f + GustWave * 0.85f);
		const FVector2D InstantWind = BlowDir * InstantSpeed;

		const FVector Prev = Advection;
		const double PrevPhase = FoliagePhase;
		AUSCWeatherDirector::StepRainAndWindIntegration(Advection, FoliagePhase, InstantWind, InstantSpeed, Dt);

		auto WrappedDelta = [](double Curr, double Old, double Period) -> double
		{
			double D = Curr - Old;
			if (D > Period * 0.5) { D -= Period; }
			if (D < -Period * 0.5) { D += Period; }
			return D;
		};

		const double Dx = WrappedDelta(Advection.X, Prev.X, RainAdvectionWrapCm);
		const double Dy = WrappedDelta(Advection.Y, Prev.Y, RainAdvectionWrapCm);
		const double Dz = WrappedDelta(Advection.Z, Prev.Z, RainAdvectionWrapCm);
		const double DPhase = WrappedDelta(FoliagePhase, PrevPhase, FoliagePhaseWrapRad);

		const double DownwindCm = Dx * BlowDir.X + Dy * BlowDir.Y;
		const double CrosswindCm = FMath::Abs(Dx * (-BlowDir.Y) + Dy * BlowDir.X);
		const double HorzSpeedCm = FMath::Sqrt(Dx * Dx + Dy * Dy) / Dt;

		if (DownwindCm <= 0.0 || Dz >= 0.0 || DPhase <= 0.0)
		{
			++ReversalSteps;
		}
		TestTrue(TEXT("Zero crosswind wobble"), CrosswindCm < 1e-4);
		MaxLateralSpeedCm = FMath::Max(MaxLateralSpeedCm, HorzSpeedCm);
	}

	TestEqual(TEXT("Zero wind/fall/phase reversals over 120s"), ReversalSteps, 0);
	TestTrue(TEXT("Horizontal advection speed strictly bounded (< 550 cm/s)"), MaxLateralSpeedCm > 350.0 && MaxLateralSpeedCm < 550.0);

	for (const double PeriodCm : { 400.0, 600.0, 800.0, 1000.0, 1200.0, 2000.0 })
	{
		const double Ratio = RainAdvectionWrapCm / PeriodCm;
		TestTrue(FString::Printf(TEXT("Wrap period exact multiple of %.0f cm"), PeriodCm), FMath::Abs(Ratio - FMath::RoundToDouble(Ratio)) < 1e-9);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FUSCDualCelestialExposureTest,
	"USC.Weather.DualCelestialExposureAndShadows",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUSCDualCelestialExposureTest::RunTest(const FString& Parameters)
{
	// 1. Clear & overcast EV100 curves must be strictly monotonic from deep night (-15 deg) to midday (+75 deg)
	float PrevClearEv = -100.0f;
	float PrevRainEv = -100.0f;
	for (float Alt = -15.0f; Alt <= 75.0f; Alt += 1.0f)
	{
		const float ClearEv = AUSCWeatherDirector::EvaluateSolarExposureEV100(Alt, 0.0f);
		const float RainEv = AUSCWeatherDirector::EvaluateSolarExposureEV100(Alt, 1.0f);
		TestTrue(FString::Printf(TEXT("Monotonic clear EV100 at alt=%.1f"), Alt), ClearEv >= PrevClearEv - 1e-4f);
		TestTrue(FString::Printf(TEXT("Monotonic rain EV100 at alt=%.1f"), Alt), RainEv >= PrevRainEv - 1e-4f);
		TestTrue(FString::Printf(TEXT("Overcast darker than clear at alt=%.1f"), Alt), RainEv < ClearEv);
		PrevClearEv = ClearEv;
		PrevRainEv = RainEv;
	}
	TestTrue(TEXT("Blue hour anchor (-4.5 deg) == 6.5 EV"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateSolarExposureEV100(-4.5f, 0.0f), 6.5f, 0.05f));
	TestTrue(TEXT("Golden hour anchor (+6.5 deg) == 11.2 EV"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateSolarExposureEV100(6.5f, 0.0f), 11.2f, 0.05f));
	TestTrue(TEXT("Clear afternoon anchor (+40 deg) == 13.1 EV"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateSolarExposureEV100(40.0f, 0.0f), 13.1f, 0.05f));
	TestTrue(TEXT("Rain night anchor (-50 deg, overcast=1) == 4.6 EV"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateSolarExposureEV100(-50.0f, 1.0f), 4.6f, 0.05f));

	// 2. Unified 1-line NightEmissiveScale matches CAL-01 anchors
	TestTrue(TEXT("CAL-01 twilight emissive scale (6.4 EV -> 1.00)"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateNightEmissiveScale(6.4f), 1.0f, 0.02f));
	TestTrue(TEXT("CAL-01 clear night emissive scale (5.2 EV -> ~0.49)"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateNightEmissiveScale(5.2f), 0.49f, 0.03f));
	TestTrue(TEXT("CAL-01 rain night emissive scale (4.6 EV -> ~0.35)"), FMath::IsNearlyEqual(AUSCWeatherDirector::EvaluateNightEmissiveScale(4.6f), 0.35f, 0.03f));

	// 3. Opposition-surge lunar photometry: Quarter Moon (0.50) must be ~15-20% of Full Moon (1.0)
	const float QuarterScale = AUSCWeatherDirector::EvaluateLunarPhaseScale(0.5f);
	const float FullScale = AUSCWeatherDirector::EvaluateLunarPhaseScale(1.0f);
	TestTrue(FString::Printf(TEXT("Opposition surge Quarter Moon scale 0.14..0.24 (got %.3f)"), QuarterScale), QuarterScale > 0.14f && QuarterScale < 0.24f);
	TestTrue(TEXT("Full Moon scale == 1.0"), FMath::IsNearlyEqual(FullScale, 1.0f, 1e-4f));

	// 4. Over full 24h on 2026-09-26 in Hangzhou, Sun and Moon direct/shadow gates are strictly synced & mutually exclusive
	int32 SunSteps = 0;
	int32 MoonSteps = 0;
	int32 OverlapSteps = 0;
	for (int32 Step = 0; Step < 24 * 12; ++Step)
	{
		const float Hour = Step / 12.0f;
		const FUSCCelestialState S = UUSCCelestialLibrary::ComputeReferenceHangzhouState(2026, 9, 26, Hour);
		bool bSun = false, bMoon = false;
		AUSCWeatherDirector::EvaluateCelestialShadowGates(S.Sun.AltitudeDeg, S.Moon.AltitudeDeg, S.MoonIllumination, 1.0f, bSun, bMoon);
		if (bSun) { ++SunSteps; }
		if (bMoon) { ++MoonSteps; }
		if (bSun && bMoon) { ++OverlapSteps; }
	}
	TestEqual(TEXT("Sun and Moon never cast shadows simultaneously"), OverlapSteps, 0);
	TestTrue(TEXT("Sun casts shadows during daytime (>100 steps)"), SunSteps > 100);
	TestTrue(TEXT("Full Moon casts shadows during nighttime (>100 steps)"), MoonSteps > 100);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FUSCSmoothMidTransitionReblendTest,
	"USC.Weather.SmoothMidTransitionReblend",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUSCSmoothMidTransitionReblendTest::RunTest(const FString& Parameters)
{
	FUSCWeatherPreset Day;
	Day.Name = TEXT("clear_afternoon");
	Day.SunLux = 100000.0f;
	Day.ExposureEV100 = 13.1f;
	Day.Wetness = 0.0f;
	Day.RainIntensity = 0.0f;
	Day.NightLights = 0.0f;
	Day.NightEmissiveScale = 1.0f;
	Day.WindSpeedMps = 2.2f;
	Day.PostProcess.BloomIntensity = 0.45f;
	Day.PostProcess.WhiteTemp = 6250.0f;

	FUSCWeatherPreset RainNight;
	RainNight.Name = TEXT("rain_night");
	RainNight.SunLux = 0.42f;
	RainNight.ExposureEV100 = 4.6f;
	RainNight.Wetness = 1.0f;
	RainNight.RainIntensity = 1.0f;
	RainNight.NightLights = 1.0f;
	RainNight.NightEmissiveScale = 0.35f;
	RainNight.WindSpeedMps = 3.0f;
	RainNight.PostProcess.BloomIntensity = 0.70f;
	RainNight.PostProcess.WhiteTemp = 6250.0f;

	const FUSCWeatherPreset Mid = AUSCWeatherDirector::SnapshotBlendedPreset(Day, RainNight, 0.40f);
	TestTrue(TEXT("Snapshot EV100 matches exact 40% lerp"), FMath::IsNearlyEqual(Mid.ExposureEV100, FMath::Lerp(13.1f, 4.6f, 0.40f), 1e-4f));
	TestTrue(TEXT("Snapshot RainIntensity == 0.40"), FMath::IsNearlyEqual(Mid.RainIntensity, 0.40f, 1e-4f));
	TestTrue(TEXT("Snapshot BloomIntensity == 0.55"), FMath::IsNearlyEqual(Mid.PostProcess.BloomIntensity, 0.55f, 1e-4f));
	TestTrue(TEXT("Re-blending from Mid at alpha=0 starts seamlessly without jump"),
		FMath::IsNearlyEqual(AUSCWeatherDirector::SnapshotBlendedPreset(Mid, Day, 0.0f).ExposureEV100, Mid.ExposureEV100, 1e-4f));

	Day.RainStreakDensity = 1.0f;
	RainNight.RainStreakDensity = 0.65f;
	const FUSCWeatherPreset MidDensity = AUSCWeatherDirector::SnapshotBlendedPreset(Day, RainNight, 0.40f);
	TestTrue(TEXT("Snapshot RainStreakDensity matches exact 40% lerp"), FMath::IsNearlyEqual(MidDensity.RainStreakDensity, FMath::Lerp(1.0f, 0.65f, 0.40f), 1e-4f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FUSCDripClockTest,
	"USC.Weather.DripClock",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FUSCDripClockTest::RunTest(const FString& Parameters)
{
	const float Dt = 1.0f / 60.0f;
	double Phase = 0.0;
	float Runoff = 0.0f;
	float Rate = AUSCWeatherDirector::StepDripClock(Phase, Runoff, 0.0f, 0.0f, /*bSnap=*/true);
	TestEqual(TEXT("Snap to dry: rate 0"), Rate, 0.0f);

	// Constant full rain: rate converges to 1.2 Hz.
	for (int32 i = 0; i < 60 * 60; ++i)
	{
		Rate = AUSCWeatherDirector::StepDripClock(Phase, Runoff, 1.0f, Dt, false);
	}
	TestTrue(FString::Printf(TEXT("Full rain: rate converges to 1.2 Hz (got %.4f)"), Rate), FMath::IsNearlyEqual(Rate, 1.2f, 0.005f));

	// Phase increases monotonically across the 4096 wrap; the modular delta equals Rate * dt.
	Phase = 4096.0 - 0.3;
	int32 Wraps = 0;
	int32 BadSteps = 0;
	for (int32 i = 0; i < 60; ++i)
	{
		const double Prev = Phase;
		Rate = AUSCWeatherDirector::StepDripClock(Phase, Runoff, 1.0f, Dt, false);
		if (Phase < Prev) { ++Wraps; }
		const double ModDelta = FMath::Fmod(Phase - Prev + 4096.0, 4096.0);
		if (ModDelta <= 0.0 || !FMath::IsNearlyEqual(ModDelta, static_cast<double>(Rate) * Dt, 1e-6))
		{
			++BadSteps;
		}
		TestTrue(TEXT("Phase stays in [0, 4096)"), Phase >= 0.0 && Phase < 4096.0);
	}
	TestEqual(TEXT("Exactly one wrap in 1 s from 4095.7"), Wraps, 1);
	TestEqual(TEXT("Every modular phase step is positive and equals Rate*dt"), BadSteps, 0);

	// Rain stops: rate decays below 5% within 80 s and never goes negative.
	const float FullRate = Rate;
	bool bNegative = false;
	for (int32 i = 0; i < 80 * 60; ++i)
	{
		Rate = AUSCWeatherDirector::StepDripClock(Phase, Runoff, 0.0f, Dt, false);
		bNegative |= (Rate < 0.0f) || (Runoff < 0.0f);
	}
	TestTrue(FString::Printf(TEXT("Dry: rate < 5%% of full after 80 s (got %.4f of %.4f)"), Rate, FullRate), Rate < 0.05f * FullRate);
	TestTrue(TEXT("Dry: rate decays, not instantly zero (25 s drain)"), Rate > 0.0f);
	TestFalse(TEXT("Rate and runoff never negative"), bNegative);

	// Rise is faster than fall: 6 s to fill to 63%.
	Runoff = 0.0f;
	for (int32 i = 0; i < 6 * 60; ++i)
	{
		AUSCWeatherDirector::StepDripClock(Phase, Runoff, 1.0f, Dt, false);
	}
	TestTrue(FString::Printf(TEXT("Rise tau 6 s (runoff %.3f)"), Runoff), FMath::IsNearlyEqual(Runoff, 0.632f, 0.01f));
	return true;
}
#endif
