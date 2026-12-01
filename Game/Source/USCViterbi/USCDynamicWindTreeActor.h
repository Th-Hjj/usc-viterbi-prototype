#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "USCDynamicWindTreeActor.generated.h"

class UCapsuleComponent;
class UInstancedSkinnedMeshComponent;
class USceneComponent;
class USkinnedAsset;
class UTransformProviderData;

/**
 * Single-tree host for PVE + Nanite Foliage + UE 5.9 Dynamic Wind A/B evaluation.
 * Preserves exact trunk collision (blocking Pawn/Visibility) while driving the Nanite Foliage
 * skeletal mesh via UInstancedSkinnedMeshComponent + UDynamicWindData.
 */
UCLASS()
class USCVITERBI_API AUSCDynamicWindTreeActor : public AActor
{
	GENERATED_BODY()

public:
	AUSCDynamicWindTreeActor();

	virtual void BeginPlay() override;

	/** Configure the Nanite Foliage skeletal mesh, Dynamic Wind provider, single instance, and trunk collider. */
	UFUNCTION(BlueprintCallable, Category = "USC|DynamicWind")
	void ConfigureTree(
		USkinnedAsset* InSkinnedMesh,
		UTransformProviderData* InTransformProvider,
		float InTrunkRadiusCm = 24.0f,
		float InTrunkHeightCm = 420.0f);

	/** Configure a multi-instance Dynamic Wind foliage group (avenue trees, street shrubs, or flower beds). */
	UFUNCTION(BlueprintCallable, Category = "USC|DynamicWind")
	void ConfigureFoliageInstances(
		USkinnedAsset* InSkinnedMesh,
		UTransformProviderData* InTransformProvider,
		const TArray<FTransform>& WorldTransforms,
		bool bEnableMeshCollision = false,
		int32 StartCullDistanceCm = 0,
		int32 EndCullDistanceCm = 0);

	/** Push wind direction, speed (m/s), and amplitude to the world's UDynamicWindSubsystem. */
	UFUNCTION(BlueprintCallable, Category = "USC|DynamicWind")
	void ApplyWindSettings();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|DynamicWind")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|DynamicWind")
	TObjectPtr<UInstancedSkinnedMeshComponent> FoliageMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|DynamicWind")
	TObjectPtr<UCapsuleComponent> TrunkCollision;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|DynamicWind")
	FVector WindDirection = FVector(0.82f, 0.57f, 0.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|DynamicWind", meta = (ClampMin = "0.0", ClampMax = "30.0"))
	float WindSpeedMps = 6.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|DynamicWind", meta = (ClampMin = "0.0", ClampMax = "5.0"))
	float WindAmplitude = 1.25f;
};
