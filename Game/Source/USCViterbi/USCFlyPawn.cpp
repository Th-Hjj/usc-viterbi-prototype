#include "USCFlyPawn.h"

#include "Components/SphereComponent.h"
#include "Engine/Engine.h"
#include "GameFramework/FloatingPawnMovement.h"
#include "GameFramework/PlayerController.h"

AUSCFlyPawn::AUSCFlyPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	bAddDefaultMovementBindings = true;

	// Small body so the camera can get close to walls, paving and furniture.
	if (USphereComponent* Sphere = GetCollisionComponent())
	{
		Sphere->InitSphereRadius(18.0f);
	}
	// The default pawn shows a sphere mesh; a camera has no body.
	if (UStaticMeshComponent* Body = GetMeshComponent())
	{
		Body->SetVisibility(false);
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

void AUSCFlyPawn::SetNoClip(bool bEnable)
{
	bNoClip = bEnable;
	SetActorEnableCollision(!bNoClip);
}

void AUSCFlyPawn::ApplySpeed(bool bBoost)
{
	if (UFloatingPawnMovement* Movement = Cast<UFloatingPawnMovement>(GetMovementComponent()))
	{
		const float Speed = CruiseSpeed * (bBoost ? BoostMultiplier : 1.0f);
		Movement->MaxSpeed = Speed;
		// Reach cruise speed in about a third of a second and stop in a quarter, at any speed setting.
		Movement->Acceleration = Speed * 3.0f;
		Movement->Deceleration = Speed * 4.0f;
	}
}

void AUSCFlyPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const APlayerController* Player = Cast<APlayerController>(GetController());
	if (Player == nullptr)
	{
		return;
	}

	bool bSpeedChanged = false;
	if (Player->WasInputKeyJustPressed(EKeys::MouseScrollUp))
	{
		CruiseSpeed = FMath::Min(CruiseSpeed * SpeedStep, MaxCruiseSpeed);
		bSpeedChanged = true;
	}
	if (Player->WasInputKeyJustPressed(EKeys::MouseScrollDown))
	{
		CruiseSpeed = FMath::Max(CruiseSpeed / SpeedStep, MinCruiseSpeed);
		bSpeedChanged = true;
	}
	if (Player->WasInputKeyJustPressed(EKeys::N))
	{
		SetNoClip(!bNoClip);
		if (GEngine != nullptr)
		{
			GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()) + 2, 2.0f, FColor::Cyan,
				bNoClip ? TEXT("Fly: pass through geometry ON") : TEXT("Fly: pass through geometry OFF"));
		}
	}
	if (bSpeedChanged && GEngine != nullptr)
	{
		GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()) + 1, 1.5f, FColor::Cyan,
			FString::Printf(TEXT("Fly speed: %.1f m/s"), CruiseSpeed / 100.0f));
	}

	ApplySpeed(Player->IsInputKeyDown(EKeys::LeftShift));
}
