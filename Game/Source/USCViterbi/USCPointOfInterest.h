#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "USCPointOfInterest.generated.h"

class UArrowComponent;
class UBoxComponent;

UENUM(BlueprintType)
enum class EUSCPointOfInterestType : uint8
{
	Entrance,
	Pickup,
	Dropoff,
	Parking
};

UCLASS()
class USCVITERBI_API AUSCPointOfInterest : public AActor
{
	GENERATED_BODY()

public:
	AUSCPointOfInterest();

	UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "USC|Point of Interest")
	FName EntityId;

	UPROPERTY(EditInstanceOnly, BlueprintReadOnly, Category = "USC|Point of Interest")
	FName ParentEntityId;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "USC|Point of Interest")
	EUSCPointOfInterestType PointType = EUSCPointOfInterestType::Entrance;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "USC|Point of Interest")
	TObjectPtr<UBoxComponent> TriggerBox;

#if WITH_EDITORONLY_DATA
	UPROPERTY(VisibleAnywhere, Category = "USC|Point of Interest")
	TObjectPtr<UArrowComponent> HeadingArrow;
#endif
};
