#include "USCDynamicWindTreeActor.h"

#include "Animation/TransformProviderData.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedSkinnedMeshComponent.h"
#include "Components/SceneComponent.h"
#include "DynamicWindParameters.h"
#include "DynamicWindSubsystem.h"
#include "Engine/CollisionProfile.h"
#include "Engine/SkinnedAsset.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "USCWeatherDirector.h"

AUSCDynamicWindTreeActor::AUSCDynamicWindTreeActor()
{
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	FoliageMesh = CreateDefaultSubobject<UInstancedSkinnedMeshComponent>(TEXT("FoliageMesh"));
	FoliageMesh->SetupAttachment(Root);
	FoliageMesh->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
	FoliageMesh->SetGenerateOverlapEvents(false);
	FoliageMesh->SetCastShadow(true);

	TrunkCollision = CreateDefaultSubobject<UCapsuleComponent>(TEXT("TrunkCollision"));
	TrunkCollision->SetupAttachment(Root);
	TrunkCollision->InitCapsuleSize(24.0f, 210.0f);
	TrunkCollision->SetRelativeLocation(FVector(0.0f, 0.0f, 210.0f));
	TrunkCollision->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	TrunkCollision->SetVisibility(false);
	TrunkCollision->SetHiddenInGame(true);
}

void AUSCDynamicWindTreeActor::BeginPlay()
{
	Super::BeginPlay();
	// When an AUSCWeatherDirector exists in the level, let it act as the Single Source of Truth for wind
	// so trees, rain streaks, eaves drips, and shelter ground wetness stay 100% synchronized.
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AUSCWeatherDirector> It(World); It; ++It)
		{
			return;
		}
	}
	ApplyWindSettings();
}

void AUSCDynamicWindTreeActor::ConfigureTree(
	USkinnedAsset* InSkinnedMesh,
	UTransformProviderData* InTransformProvider,
	float InTrunkRadiusCm,
	float InTrunkHeightCm)
{
	if (TrunkCollision)
	{
		if (InTrunkRadiusCm > 0.0f)
		{
			const float HalfH = FMath::Max(InTrunkHeightCm * 0.5f, InTrunkRadiusCm);
			TrunkCollision->SetCapsuleSize(InTrunkRadiusCm, HalfH, true);
			TrunkCollision->SetRelativeLocation(FVector(0.0f, 0.0f, HalfH));
			TrunkCollision->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			TrunkCollision->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
		}
		else
		{
			TrunkCollision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		TrunkCollision->SetVisibility(false);
		TrunkCollision->SetHiddenInGame(true);
	}

	if (FoliageMesh)
	{
		FoliageMesh->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
		FoliageMesh->ClearInstances();
		FoliageMesh->SetSkinnedAssetAndUpdate(InSkinnedMesh, true);
		if (InTransformProvider)
		{
			FoliageMesh->SetTransformProvider(InTransformProvider);
		}
		if (InSkinnedMesh)
		{
			FoliageMesh->AddInstance(FTransform::Identity, 0, false);
		}
		FoliageMesh->MarkRenderStateDirty();
	}

	ApplyWindSettings();
}

void AUSCDynamicWindTreeActor::ConfigureFoliageInstances(
	USkinnedAsset* InSkinnedMesh,
	UTransformProviderData* InTransformProvider,
	const TArray<FTransform>& WorldTransforms,
	bool bEnableMeshCollision,
	int32 StartCullDistanceCm,
	int32 EndCullDistanceCm)
{
	if (TrunkCollision)
	{
		TrunkCollision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		TrunkCollision->SetVisibility(false);
		TrunkCollision->SetHiddenInGame(true);
	}

	if (FoliageMesh)
	{
		FoliageMesh->SetCollisionProfileName(
			bEnableMeshCollision ? UCollisionProfile::BlockAll_ProfileName : UCollisionProfile::NoCollision_ProfileName);
		FoliageMesh->ClearInstances();
		FoliageMesh->SetSkinnedAssetAndUpdate(InSkinnedMesh, true);
		if (InTransformProvider)
		{
			FoliageMesh->SetTransformProvider(InTransformProvider);
		}
		if (InSkinnedMesh && WorldTransforms.Num() > 0)
		{
			TArray<int32> AnimIndices;
			AnimIndices.Init(0, WorldTransforms.Num());
			FoliageMesh->AddInstances(WorldTransforms, AnimIndices, false, /*bWorldSpace=*/true);
		}
		if (StartCullDistanceCm > 0 || EndCullDistanceCm > 0)
		{
			FoliageMesh->SetCullDistances(StartCullDistanceCm, EndCullDistanceCm);
		}
		FoliageMesh->MarkRenderStateDirty();
	}

	ApplyWindSettings();
}

void AUSCDynamicWindTreeActor::ApplyWindSettings()
{
	if (UWorld* World = GetWorld())
	{
		if (UDynamicWindSubsystem* WindSys = World->GetSubsystem<UDynamicWindSubsystem>())
		{
			FDynamicWindParameters Params;
			Params.WindDirection = WindDirection.GetSafeNormal();
			if (Params.WindDirection.IsNearlyZero())
			{
				Params.WindDirection = FVector(1.0f, 0.0f, 0.0f);
			}
			Params.WindSpeed = WindSpeedMps;
			Params.WindAmplitude = WindAmplitude;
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
}
