#pragma once

#include "CoreMinimal.h"
#include "Engine/Scene.h"
#include "GameFramework/Actor.h"
#include "USCCelestialEphemeris.h"
#include "USCWeatherDirector.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class ALight;
class APointLight;
class APostProcessVolume;
class ASkyAtmosphere;
class ASkyLight;
class ASpotLight;
class AVolumetricCloud;
class UMaterialParameterCollection;
class UPostProcessComponent;

/**
 * One weather preset in the form the game applies it. The values come from
 * Tools/unreal/weather_presets.json, which stays the place to edit them;
 * setup_weather.py copies them into the director of a level.
 */
USTRUCT(BlueprintType)
struct FUSCWeatherPreset
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	FString Title;

	/** Compass direction the key light arrives from: 0 north, 90 east. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	float SunFromAzimuthDeg = 180.0f;

	/** Degrees above the horizon; negative once the sun has set. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	float SunElevationDeg = 45.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	float SunLux = 100000.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	FLinearColor SunColor = FLinearColor::White;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	float SunVolumetricScattering = 1.0f;

	/** False when the key light only colours the sky and must not light surfaces. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	bool bSunDirect = true;

	/** False under thick overcast or night rain so SkyAtmosphere does not draw a sun disk. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	bool bAtmosphereSunLight = true;

	/** Angular diameter of the directional light source in degrees (wider softens overcast shadows). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Key Light")
	float SunSourceAngleDeg = 0.5357f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky")
	float SkyLightIntensity = 1.0f;

	/** Solid colour used for the sky light's lower hemisphere (soft ground / city bounce under eaves and trees). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky")
	FLinearColor LowerHemisphereColor = FLinearColor(0.02f, 0.02f, 0.02f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky")
	float MieScatteringScale = 0.004f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky")
	float RayleighScatteringScale = 0.0331f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky")
	FLinearColor SkyLuminanceFactor = FLinearColor::White;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sky")
	bool bClouds = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	float FogDensity = 0.01f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	float FogHeightFalloff = 0.1f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	float FogStartDistanceCm = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	float FogMaxOpacity = 1.0f;

	/** The fog's own luminance in nits. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	FLinearColor FogInscattering = FLinearColor::Black;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	bool bVolumetricFog = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	float FogExtinctionScale = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fog")
	FLinearColor FogAlbedo = FLinearColor::White;

	/** Fixed exposure and the colour grade. Every preset overrides the same settings. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	FPostProcessSettings PostProcess;

	/** Fixed EV100 mirrored from PostProcess so actors (e.g. vehicle lights/dash) can calibrate emissives. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float ExposureEV100 = 12.9f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float Wetness = 0.0f;

	/** Active rainfall rate 0..1 (decoupled from Wetness and NightLights). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float RainIntensity = 0.0f;

	/** Fraction of falling-rain streaks drawn (MPC RainStreakDensity); no effect while RainIntensity is 0. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather", meta = (ClampMin = "0.0", ClampMax = "2.0"))
	float RainStreakDensity = 1.0f;

	/** Pure 0..1 day-to-night switch (0 in clear/overcast day, ~1 in twilight/night). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float NightLights = 0.0f;

	/** Exposure-compensated luminance multiplier for night emissives (1.0 at twilight, lower at deeper EV100). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Weather")
	float NightEmissiveScale = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lights")
	float StreetLightLumens = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lights")
	float StreetLightHaze = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lights")
	float PlazaLightLumens = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lights")
	float CanopyFillLumens = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lights")
	float FountainLightLumens = 0.0f;

	/** Compass direction wind arrives FROM (0 north, 90 east, 225 southwest). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wind")
	float WindFromAzimuthDeg = 225.0f;

	/** Mean wind speed in m/s driving DynamicWind trees, slanted rain, eaves drips, and shelter wetness. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wind", meta = (ClampMin = "0.0", ClampMax = "30.0"))
	float WindSpeedMps = 2.5f;

	/** Gust amplitude scaling DynamicWind flutter and instantaneous rain slant gusts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wind", meta = (ClampMin = "0.0", ClampMax = "5.0"))
	float WindGustAmplitude = 0.4f;

	/** When true, Sun/Moon azimuth and altitude derive from real Hangzhou astronomical ephemeris for the anchor date/time. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Celestial")
	bool bUseAstronomicalAnchor = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Celestial")
	int32 AnchorYear = 2026;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Celestial")
	int32 AnchorMonth = 9;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Celestial")
	int32 AnchorDay = 26;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Celestial")
	float AnchorLocalHour = 14.5f;

	/** 0..1 visibility of lunar disk and stars through cloud cover (0 in overcast/rain, 1 in clear sky). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Celestial", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float MoonVisibility = 1.0f;
};

/**
 * Changes the weather while the game runs.
 *
 * The level's weather rig is every actor tagged USC.Weather: key light, sky, fog,
 * clouds, post-process volume, street and fountain lights. The level is saved with
 * one preset already applied; this actor blends the rig from the current preset to
 * another one over a few seconds. During play the number keys 1 to 9 pick a preset.
 */
UCLASS()
class USCVITERBI_API AUSCWeatherDirector : public AActor
{
	GENERATED_BODY()

public:
	AUSCWeatherDirector();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;

	/** Blend to a preset by name. Re-switching mid-transition smoothly snapshots the current state and blends immediately. */
	UFUNCTION(BlueprintCallable, Category = "USC|Weather")
	void SetWeather(FName PresetName, float Seconds = -1.0f);

	/** Pure deterministic preset interpolator used for smooth mid-transition re-switching and unit tests. */
	static FUSCWeatherPreset SnapshotBlendedPreset(const FUSCWeatherPreset& A, const FUSCWeatherPreset& B, float Alpha);

	/** Immediately apply a named preset in Editor or Runtime (single source of truth for setup_weather.py). */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "USC|Weather")
	bool ApplyPresetImmediate(FName PresetName);

	/** The preset the rig shows, or is blending towards. */
	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	FName GetWeather() const { return Target.Name; }

	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	bool IsBlending() const { return bBlending; }

	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentWetness() const { return CurrentWetness; }

	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentRainIntensity() const { return CurrentRainIntensity; }

	/** Preset-blended streak density (ignores the console override). */
	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentRainStreakDensity() const { return CurrentRainStreakDensity; }

	/** Streak density actually pushed to the MPC: the console override when active, else the blended preset value. */
	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetEffectiveRainStreakDensity() const;

	/** 0..1 water running off fixtures; lags rain intensity (fills in ~6 s, drains in ~25 s). */
	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentDripRunoff() const { return CurrentDripRunoff; }

	/** Drip rate in Hz for a unit static-fixture emitter (1.2 x runoff). */
	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentDripRateHz() const { return CurrentDripRateHz; }

	/** Integrated drip phase (cycles, wrapped to [0, 4096)) pushed as DripClock.x. */
	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetDripPhase() const { return static_cast<float>(AccumulatedDripPhase); }

	/** Override the falling-rain streak density (console: usc.Rain.Density <0..2>). */
	UFUNCTION(BlueprintCallable, Category = "USC|Weather")
	static void SetRainDensityOverride(float Density);

	/** Clear the streak density override (console: usc.Rain.ClearDensity). */
	UFUNCTION(BlueprintCallable, Category = "USC|Weather")
	static void ClearRainDensityOverride();

	/**
	 * Pure drip-clock step (unit-testable). Runoff follows saturate(RainIntensity) with a 6 s rise / 25 s fall
	 * time constant (snaps when bSnap); Rate = 1.2 * Runoff Hz; Phase += Rate * dt in double, wrapped to [0, 4096).
	 * Returns the new Rate.
	 */
	static float StepDripClock(double& InOutPhase, float& InOutRunoff, float RainIntensity, float DeltaSeconds, bool bSnap);

	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentNightLights() const { return CurrentNightLights; }

	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentNightEmissiveScale() const { return CurrentNightEmissiveScale; }

	UFUNCTION(BlueprintPure, Category = "USC|Weather")
	float GetCurrentExposureEV100() const { return CurrentExposureEV100; }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather")
	TArray<FUSCWeatherPreset> Presets;

	/** The preset the level was saved with. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather")
	FName InitialPreset;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather")
	TObjectPtr<UMaterialParameterCollection> Collection;

	/** Dedicated MPC (/Game/USC/Weather/MPC_WindRain) carrying InstantWind, WetnessWind, CameraVelocity. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather")
	TObjectPtr<UMaterialParameterCollection> WindRainCollection;

	/** Dedicated MPC (/Game/USC/Weather/MPC_Celestial) carrying MoonDiskVisibility, StarVisibility, MoonIllumination. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	TObjectPtr<UMaterialParameterCollection> CelestialCollection;

	/** Override live wind from C++/BP/Console (FromAzimuthDeg = direction wind blows FROM). */
	UFUNCTION(BlueprintCallable, Category = "USC|Wind")
	static void SetWindOverride(float FromAzimuthDeg, float SpeedMps, float GustAmplitude = 1.2f);

	UFUNCTION(BlueprintCallable, Category = "USC|Wind")
	static void ClearWindOverride();

	UFUNCTION(BlueprintPure, Category = "USC|Wind")
	FVector2D GetInstantWindXYMps() const { return InstantWindXYMps; }

	UFUNCTION(BlueprintPure, Category = "USC|Wind")
	FVector2D GetWetnessWindXYMps() const { return WetnessWindXYMps; }

	/** CPU-integrated world-space rain advection (cm, wrapped seamlessly at 240000 cm) eliminating shader v(t)*Time whip. */
	UFUNCTION(BlueprintPure, Category = "USC|Wind")
	FVector GetRainAdvectionOffsetCm() const { return AccumulatedRainAdvectionCm; }

	/** CPU-integrated foliage wind sway phase (radians) eliminating shader sin(Time * f(t)) phase reversal. */
	UFUNCTION(BlueprintPure, Category = "USC|Wind")
	float GetFoliageWindPhase() const { return static_cast<float>(AccumulatedFoliageWindPhase); }

	/** Pure deterministic integrator step exposed for unit testing and exact offline verification. */
	static void StepRainAndWindIntegration(
		FVector& InOutRainAdvectionCm,
		double& InOutFoliageWindPhase,
		const FVector2D& InstantWindXYMps,
		float InstantSpeedMps,
		float DeltaSeconds);

	// -------------------------------------------------------------------------
	// WTH-03: Real Hangzhou Astronomical Sun & Moon Dual-Celestial System
	// -------------------------------------------------------------------------
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	float LatitudeDeg = 34.0205f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	float LongitudeDeg = -118.2890f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	float TimezoneOffsetHours = -8.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	int32 CelestialYear = 2026;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	int32 CelestialMonth = 9;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	int32 CelestialDay = 26;

	/** Local solar clock time in hours (0..24, UTC+8). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial", meta = (ClampMin = "0.0", ClampMax = "24.0"))
	float CelestialLocalHour = 14.5f;

	/** When true, Sun/Moon/Sky/Exposure/NightLights are driven continuously by real Hangzhou ephemeris. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial")
	bool bDynamicTimeOfDay = false;

	/** Game minutes advanced per real second when bDynamicTimeOfDay is true (0 = paused at exact clock, 60 = 1 hr/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial", meta = (ClampMin = "0.0", ClampMax = "720.0"))
	float TimeScaleMinutesPerSecond = 0.0f;

	/** Clear-sky visibility 0..1 modulating celestial disks & lunar direct light in dynamic cycle mode. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float ClearSkyVisibility = 1.0f;

	/** Urban night skyglow intensity 0..1.5 (1.0 = Hangzhou CBD Bortle 8-9, 0.35 = West Lake hills Bortle 6-7). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Celestial", meta = (ClampMin = "0.0", ClampMax = "2.0"))
	float UrbanSkyglow = 1.0f;

	/** True locks AutoExposureMin == Max for deterministic CAL-01 LookDev audits; false allows tight city-riding adaptation. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather")
	bool bLockExposureForCalibration = true;

	/** Half-range (EV stops) around astronomical EV100 when bLockExposureForCalibration is false (e.g. bright square <-> dark alley). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather", meta = (ClampMin = "0.0", ClampMax = "2.0"))
	float GameplayExposureHalfRangeEV = 0.65f;

	/** Set exact Hangzhou date & local time (UTC+8) and optionally activate continuous astronomical lighting. */
	UFUNCTION(BlueprintCallable, Category = "USC|Celestial")
	void SetCelestialDateTime(int32 Year, int32 Month, int32 Day, float LocalHour, bool bEnableDynamicCycle = true);

	/** Set continuous time-lapse rate in game minutes per real second (0 pauses clock; >0 enables dynamic cycle). */
	UFUNCTION(BlueprintCallable, Category = "USC|Celestial")
	void SetCelestialTimeScale(float GameMinutesPerRealSecond);

	/** Toggle continuous astronomical time-of-day mode vs fixed preset mode. */
	UFUNCTION(BlueprintCallable, Category = "USC|Celestial")
	void SetDynamicTimeOfDayEnabled(bool bEnabled);

	UFUNCTION(BlueprintPure, Category = "USC|Celestial")
	FUSCCelestialState GetCurrentCelestialState() const { return CurrentCelestialState; }

	UFUNCTION(BlueprintPure, Category = "USC|Celestial")
	bool IsDynamicTimeOfDayEnabled() const { return bDynamicTimeOfDay; }

	/** Pure physical EV100 exposure curve vs solar altitude and overcast/rain darkness factor 0..1. */
	static float EvaluateSolarExposureEV100(float SunAltitudeDeg, float OvercastFactor = 0.0f);

	/** Exposure-compensated emissive multiplier matching CAL-01 anchors (6.4 EV -> 1.00, 5.2 EV -> 0.49, 4.6 EV -> 0.35). */
	static float EvaluateNightEmissiveScale(float ExposureEV100);

	/** Realistic lunar regolith opposition-surge brightness factor (Quarter Moon ~10-15% of Full Moon). */
	static float EvaluateLunarPhaseScale(float MoonIllumination);

	/** Mutually exclusive Sun/Moon direct & shadow gating with zero unshadowed horizon leak windows. */
	static void EvaluateCelestialShadowGates(
		float SunAltitudeDeg,
		float MoonAltitudeDeg,
		float MoonIllumination,
		float ClearVisibility,
		bool& OutSunDirectAndShadow,
		bool& OutMoonDirectAndShadow);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Weather", meta = (ClampMin = "0.0"))
	float BlendSeconds = 5.0f;

	/** Carries the incoming preset's exposure and grade while a blend runs. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|Weather")
	TObjectPtr<UPostProcessComponent> Incoming;

private:
	const FUSCWeatherPreset* FindPreset(FName PresetName) const;
	void RefreshRigActorBindings();
	void RegisterRigActor(AActor* Actor, bool bSyncImmediately);
	void HandleLevelAddedToWorld(ULevel* InLevel, UWorld* InWorld);
	void HandleActorSpawned(AActor* SpawnedActor);
	void ApplyLocalLightsState(float StreetLumens, float StreetHaze, float PlazaLumens, float CanopyLumens, float FountainLumens);
	void SyncSingleLocalLight(ALight* LightActor, uint8 CategoryIdx) const;
	void ApplyExposureToPostSettings(FPostProcessSettings& Settings, float CenterEV100) const;
	void StartBlend(const FUSCWeatherPreset& To, float Seconds);
	void ApplyBlend(float Alpha, bool bForceSkyRecapture = false);
	void FinishBlend();
	void UpdateUnifiedWind(float DeltaSeconds, bool bSnapWetness, bool bSnapRunoff = false);
	void UpdateCelestialSystem(float DeltaSeconds, bool bForceSkyRecapture);
	void ApplyMoonAndCelestialMPC(const FUSCCelestialState& State, bool bSunDirectActive, float MoonVisibility, bool bAllowMoonDirect);
	void ApplyDynamicCelestialLighting(const FUSCCelestialState& State, bool bForceSkyRecapture);

	FUSCWeatherPreset Source;
	FUSCWeatherPreset Target;
	FName Queued;
	float QueuedSeconds = -1.0f;
	float BlendElapsed = 0.0f;
	float BlendDuration = 0.0f;
	bool bBlending = false;

	float CurrentWetness = 0.0f;
	float CurrentRainIntensity = 0.0f;
	float CurrentRainStreakDensity = 1.0f;
	float CurrentDripRunoff = 0.0f;
	float CurrentDripRateHz = 0.0f;
	double AccumulatedDripPhase = 0.0;
	float CurrentNightLights = 0.0f;
	float CurrentNightEmissiveScale = 1.0f;
	float CurrentExposureEV100 = 12.9f;
	float CurrentStreetLumens = 0.0f;
	float CurrentStreetHaze = 0.0f;
	float CurrentPlazaLumens = 0.0f;
	float CurrentCanopyLumens = 0.0f;
	float CurrentFountainLumens = 0.0f;
	float CurrentWindAzimuthDeg = 225.0f;
	float CurrentWindSpeedMps = 2.5f;
	float CurrentWindGustAmp = 0.4f;
	float WindTimeSec = 0.0f;
	FVector2D InstantWindXYMps = FVector2D::ZeroVector;
	FVector2D WetnessWindXYMps = FVector2D::ZeroVector;
	FVector AccumulatedRainAdvectionCm = FVector::ZeroVector;
	double AccumulatedFoliageWindPhase = 0.0;
	FVector PrevCameraLocCm = FVector::ZeroVector;
	FVector SmoothedCamVelCm = FVector::ZeroVector;
	bool bHasPrevCamLoc = false;
	uint32 LastWindOverrideSeq = 0;

	FUSCCelestialState CurrentCelestialState;
	uint32 LastTimeCommandSeq = 0;
	uint32 LastExposureLockSeq = 0;
	FDelegateHandle LevelAddedHandle;
	FDelegateHandle ActorSpawnedHandle;

	UPROPERTY(Transient)
	TObjectPtr<ADirectionalLight> KeyLight;
	UPROPERTY(Transient)
	TObjectPtr<ADirectionalLight> MoonLight;
	UPROPERTY(Transient)
	TObjectPtr<ASkyLight> SkyLight;
	UPROPERTY(Transient)
	TObjectPtr<ASkyAtmosphere> Atmosphere;
	UPROPERTY(Transient)
	TObjectPtr<AExponentialHeightFog> Fog;
	UPROPERTY(Transient)
	TObjectPtr<AVolumetricCloud> Clouds;
	UPROPERTY(Transient)
	TObjectPtr<APostProcessVolume> PostVolume;

	// Weak pointers support full-city World Partition streaming (unloaded cells compact automatically).
	TArray<TWeakObjectPtr<ALight>> StreetLights;
	TArray<TWeakObjectPtr<ALight>> PlazaLights;
	TArray<TWeakObjectPtr<ALight>> CanopyFillLights;
	TArray<TWeakObjectPtr<ALight>> FountainLights;
};
