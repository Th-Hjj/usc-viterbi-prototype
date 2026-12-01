#include "CoreMinimal.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
	// Far cards (Tools/unreal/experiments/far_card_build.py). A thin facade part is drawn as real geometry
	// while it is at least this many pixels wide on screen and as a baked picture on the wall card once it
	// is narrower. The materials read the value from this collection; a material may use two collections at
	// most and the wall materials already use this one and MPC_Weather, so the value lives here.
	const TCHAR* FarCardCollectionPath = TEXT("/Game/USC/Weather/MPC_WindRain.MPC_WindRain");
	const FName FarCardMinPixelsName(TEXT("FarCardMinPixels"));

	FAutoConsoleCommand CCmdFarCardMinPixels(
		TEXT("usc.FarCard.MinPixels"),
		TEXT("Width in pixels below which thin facade parts switch from geometry to the baked card: usc.FarCard.MinPixels <0.05..50> (default 1.5; larger switches closer)."),
		FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
		{
			if (Args.Num() < 1)
			{
				UE_LOG(LogTemp, Warning, TEXT("Usage: usc.FarCard.MinPixels <0.05..50>"));
				return;
			}
			UMaterialParameterCollection* Collection = LoadObject<UMaterialParameterCollection>(nullptr, FarCardCollectionPath);
			if (Collection == nullptr || GEngine == nullptr)
			{
				UE_LOG(LogTemp, Warning, TEXT("usc.FarCard.MinPixels: %s is missing."), FarCardCollectionPath);
				return;
			}
			const float Value = FMath::Clamp(FCString::Atof(*Args[0]), 0.05f, 50.0f);
			for (const FWorldContext& Context : GEngine->GetWorldContexts())
			{
				if (UWorld* World = Context.World())
				{
					UKismetMaterialLibrary::SetScalarParameterValue(World, Collection, FarCardMinPixelsName, Value);
				}
			}
			UE_LOG(LogTemp, Display, TEXT("FarCardMinPixels = %.2f"), Value);
		}));
}
