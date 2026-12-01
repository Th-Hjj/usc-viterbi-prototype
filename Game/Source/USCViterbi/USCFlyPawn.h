#pragma once

#include "CoreMinimal.h"
#include "GameFramework/DefaultPawn.h"
#include "USCFlyPawn.generated.h"

/**
 * Free-flight camera for walking through the scene.
 * WASD + mouse to fly, E/Q (or Space/C) up and down, mouse wheel changes speed,
 * Left Shift boosts, N toggles passing through geometry.
 * Number keys, T and [ ] stay with AUSCWeatherDirector (weather presets and time of day).
 */
UCLASS()
class USCVITERBI_API AUSCFlyPawn : public ADefaultPawn
{
	GENERATED_BODY()

public:
	AUSCFlyPawn();

	virtual void Tick(float DeltaSeconds) override;

	/** Cruise speed in cm/s. 450 is a brisk walk; the wheel scales it by SpeedStep per notch. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Fly")
	float CruiseSpeed = 450.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Fly")
	float MinCruiseSpeed = 60.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Fly")
	float MaxCruiseSpeed = 12000.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Fly")
	float SpeedStep = 1.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Fly")
	float BoostMultiplier = 4.0f;

	/** When true the camera passes through geometry. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "USC|Fly")
	bool bNoClip = false;

	UFUNCTION(BlueprintCallable, Category = "USC|Fly")
	void SetNoClip(bool bEnable);

private:
	void ApplySpeed(bool bBoost);
};
