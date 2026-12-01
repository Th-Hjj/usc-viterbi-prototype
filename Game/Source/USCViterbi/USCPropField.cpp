#include "USCPropField.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"

AUSCPropField::AUSCPropField()
{
	Instances = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Instances"));
	Instances->SetMobility(EComponentMobility::Static);
	SetRootComponent(Instances);
}

void AUSCPropField::SetInstances(UStaticMesh* Mesh, const TArray<FTransform>& Transforms)
{
	Modify();
	Instances->Modify();
	Instances->ClearInstances();
	Instances->SetStaticMesh(Mesh);
	Instances->AddInstances(Transforms, false, true);
}

int32 AUSCPropField::GetInstanceCount() const
{
	return Instances->GetInstanceCount();
}
