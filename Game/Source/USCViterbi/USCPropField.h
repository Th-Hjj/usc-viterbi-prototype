#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "USCPropField.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

/**
 * Every placement of one street prop in a level, held as instances of a single mesh.
 *
 * Street furniture is laid out by the data pipeline in the hundreds. One actor per kind of prop
 * keeps the level to a handful of files instead of one per lamp post, and replacing the layout is
 * a single call. Gameplay never refers to an individual instance; anything that needs an identity
 * is an AUSCEntityActor instead.
 */
UCLASS()
class USCVITERBI_API AUSCPropField : public AActor
{
	GENERATED_BODY()

public:
	AUSCPropField();

	/** Replace all instances. Transforms are in world space. */
	UFUNCTION(BlueprintCallable, Category = "USC|Props")
	void SetInstances(UStaticMesh* Mesh, const TArray<FTransform>& Transforms);

	UFUNCTION(BlueprintPure, Category = "USC|Props")
	int32 GetInstanceCount() const;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|Props")
	TObjectPtr<UInstancedStaticMeshComponent> Instances;
};
