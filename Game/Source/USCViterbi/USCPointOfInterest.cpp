#include "USCPointOfInterest.h"

#include "Components/ArrowComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"

AUSCPointOfInterest::AUSCPointOfInterest()
{
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("PointRoot")));

	TriggerBox = CreateDefaultSubobject<UBoxComponent>(TEXT("TriggerBox"));
	TriggerBox->SetupAttachment(GetRootComponent());
	TriggerBox->SetCollisionProfileName(TEXT("Trigger"));
	TriggerBox->SetGenerateOverlapEvents(true);

#if WITH_EDITORONLY_DATA
	HeadingArrow = CreateEditorOnlyDefaultSubobject<UArrowComponent>(TEXT("HeadingArrow"));
	if (HeadingArrow)
	{
		HeadingArrow->SetupAttachment(GetRootComponent());
	}
#endif
}
