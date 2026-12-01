#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "USCEntityActor.generated.h"

class UBoxComponent;
class UStaticMeshComponent;

UCLASS()
class USCVITERBI_API AUSCEntityActor : public AActor
{
	GENERATED_BODY()

public:
	AUSCEntityActor();

	UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "USC|Entity")
	FName EntityId;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|Entity")
	TObjectPtr<UStaticMeshComponent> VisualMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|Entity")
	TObjectPtr<UBoxComponent> CollisionBox;
};
