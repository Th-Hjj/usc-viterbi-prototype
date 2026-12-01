#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "USCPuddleField.generated.h"

USTRUCT(BlueprintType)
struct FUSCPuddleSample
{
	GENERATED_BODY()

	/** Standing water depth 0..1 from WaterLevel - MicroHeight (strictly shared with M_BlkSurface). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float WaterDepth = 0.0f;

	/** Raw unscaled macro HydroPotential 0..1 from the baked 6-layer hydrology mask (R channel). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float RawPuddle = 0.0f;

	/** 1 = open to rain, 0 = sheltered under canopy / shelter / bridge / overhang (G channel). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float RainExposure = 1.0f;

	/** Drainage & eave drip-line bias (B channel: 0.5 neutral, <0.5 storm drain, >0.5 eave drip). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float KerbGutter = 0.5f;

	/** 1 = carriageway or cycle track, 0 = sidewalk/plaza/block. */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float RoadMask = 0.0f;

	/** Four-level semantic surface class (A channel: 0=block, 0.333=sidewalk/plaza, 0.667=cycle, 1=carriageway). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float SurfaceClass = 0.0f;

	/** Evaluated micro-topography height (asphalt micro-relief or running-bond paver slab/grout height). */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float MicroHeight = 0.34f;

	/** Capillary damp halo 0..1 around standing water edges. */
	UPROPERTY(BlueprintReadOnly, Category = "USC|Puddle")
	float CapillaryHalo = 0.0f;
};

/**
 * Shared puddle & rain-shelter field used by both wet-road materials and scooter wheel splash.
 * Reads Data/City/build/<district>/puddle_mask.json + puddle_mask.bin (baked by fusing offline
 * 6-layer vector urban hydrology with UE 3D overhead rain-shelter traces) using exact Unreal
 * world-cm bilinear UVs and a shared WaterLevel - MicroHeight flooding model.
 */
UCLASS()
class USCVITERBI_API UUSCPuddleFieldLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Load or reload the baked puddle & rain-shelter binary grid from disk (or fall back to T_EQuad_PuddleShelterMask asset). */
	UFUNCTION(BlueprintCallable, Category = "USC|Puddle")
	static bool ReloadPuddleField(const FString& District = TEXT("equad"));

	/** Editor/runtime helper: fuse offline 6-layer hydrology prior with fast native C++ 3D overhead rain-shelter traces. */
	UFUNCTION(BlueprintCallable, Category = "USC|Puddle", meta = (WorldContext = "WorldContextObject"))
	static bool BakePuddleAndShelterMask(
		UObject* WorldContextObject,
		const FString& District = TEXT("equad"),
		float MinXCm = -34000.0f,
		float MinYCm = -34000.0f,
		float SizeXCm = 68000.0f,
		float SizeYCm = 68000.0f,
		int32 Resolution = 2048);

	/** PUD-03 editor/runtime helper: bake 16-bit 3D rain ceiling height + ground Z mask (rain_ceiling.bin)
	 *  and automatically extract architectural eaves/bridge/canopy/bus-shelter drip anchors (eaves_drips.json). */
	UFUNCTION(BlueprintCallable, Category = "USC|Puddle", meta = (WorldContext = "WorldContextObject"))
	static bool BakeRainCeilingAndEavesDrips(
		UObject* WorldContextObject,
		const FString& District = TEXT("equad"),
		float MinXCm = -34000.0f,
		float MinYCm = -34000.0f,
		float SizeXCm = 68000.0f,
		float SizeYCm = 68000.0f,
		int32 Resolution = 1024);

	/** True when a valid baked puddle grid is currently loaded in memory. */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static bool IsPuddleFieldLoaded();

	/** Evaluate the legacy 2-octave world-XY noise puddle mask (matches M_BlkSurface PUDDLE_CODE). */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static float EvaluateNoisePuddle(float WorldXCm, float WorldYCm);

	/** Evaluate shared micro-topography height (asphalt or 0.6x0.3 m running-bond flagstones) matching M_BlkSurface. */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static float EvaluateMicroHeight(float WorldXCm, float WorldYCm, float SurfaceClass);

	/** Sample either PUD-01 natural hydrology puddles (bUseGeometric=true) or legacy noise puddles at Unreal world XY (cm). */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static FUSCPuddleSample SamplePuddleAtWorldXY(float WorldXCm, float WorldYCm, bool bUseGeometric, float Wetness = 1.0f);

	/** Return [MinXCm, MinYCm, SizeXCm, SizeYCm] of the currently loaded puddle grid. */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static FVector4 GetPuddleBoundsCm();

	/** PUD-03 v2: Update the sustained wind velocity (UE XY, m/s) used for real-time shelter rain occlusion. */
	UFUNCTION(BlueprintCallable, Category = "USC|Puddle")
	static void SetRuntimeWetnessWindXY(float WindXMps, float WindYMps);

	/** PUD-03 v2: Get the current sustained wind velocity (UE XY, m/s). */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static FVector2D GetRuntimeWetnessWindXY();

	/** PUD-03 v2: Real-time 6-height-slice 3D roof-slab rain exposure (0..1) matching M_BlkSurface & M_RainStreaks 1:1. */
	UFUNCTION(BlueprintPure, Category = "USC|Puddle")
	static float EvaluateDynamicDirectRain(float WorldXCm, float WorldYCm, float WorldZCm, float WindXMps, float WindYMps);
};
