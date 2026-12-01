#include "USCTechEvalLibrary.h"

#include "DynamicRHI.h"
#include "DynamicWindParameters.h"
#include "DynamicWindSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "NiagaraComponent.h"
#include "NiagaraDataChannel.h"
#include "NiagaraDataChannelAsset.h"
#include "NiagaraDataChannelVariable.h"
#include "NiagaraDataChannel_Global.h"
#include "NiagaraEmitterInstance.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemInstance.h"
#include "NiagaraSystemInstanceController.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "AssetToolsModule.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraph/EdGraphSchema.h"
#include "EdGraphSchema_Niagara.h"
#include "IAssetTools.h"
#include "NiagaraConstants.h"
#include "NiagaraDataChannelAssetFactoryNew.h"
#include "NiagaraGraph.h"
#include "NiagaraNodeFunctionCall.h"
#include "NiagaraNodeInput.h"
#include "NiagaraNodeOp.h"
#include "NiagaraNodeOutput.h"
#include "NiagaraScript.h"
#include "NiagaraScriptFactoryNew.h"
#include "NiagaraScriptSource.h"
#include "NiagaraScriptVariable.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#include "UObject/UObjectHash.h"

class UNiagaraNodeParameterMapGet;
class UNiagaraNodeParameterMapSet;

// Forward-declare exported NiagaraEditor wizard utilities directly to bypass a UE 5.9 Preview 2
// header issue where SNiagaraModuleWizard.h marks a template function NIAGARAEDITOR_API (C2491).
namespace UE::Niagara::Wizard::Utilities
{
	NIAGARAEDITOR_API UEdGraphPin* AddReadParameterPin(const FNiagaraTypeDefinition& Type, const FName& Name, UNiagaraNodeParameterMapGet* MapGetNode);
	NIAGARAEDITOR_API UEdGraphPin* AddWriteParameterPin(const FNiagaraTypeDefinition& Type, const FName& Name, UNiagaraNodeParameterMapSet* MapSetNode);
	NIAGARAEDITOR_API UNiagaraNodeFunctionCall* CreateDataInterfaceFunctionNode(const TSubclassOf<UNiagaraDataInterface>& DataInterfaceClass, const FName& FunctionName, UNiagaraGraph* Graph);
	NIAGARAEDITOR_API UNiagaraNodeOp* CreateOpNode(const FName& OpName, UNiagaraGraph* Graph);
	NIAGARAEDITOR_API void SetDefaultBinding(UNiagaraGraph* Graph, const FName& VarName, const FName& DefaultBinding);
}
#endif

float UUSCTechEvalLibrary::GetGPUFrameTimeMs()
{
	const uint32 Cycles = RHIGetGPUFrameCycles(0);
	return static_cast<float>(FPlatformTime::ToMilliseconds(Cycles));
}

bool UUSCTechEvalLibrary::ConfigureDynamicWind(
	UObject* WorldContextObject,
	FVector WindDirection,
	float WindSpeedMps,
	float WindAmplitude)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World)
	{
		return false;
	}
	UDynamicWindSubsystem* WindSys = World->GetSubsystem<UDynamicWindSubsystem>();
	if (!WindSys)
	{
		return false;
	}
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
	return true;
}

int32 UUSCTechEvalLibrary::GetNiagaraActiveParticleCount(UNiagaraComponent* Component)
{
	if (!Component)
	{
		return -1;
	}
	FNiagaraSystemInstanceControllerConstPtr Controller = Component->GetSystemInstanceController();
	if (!Controller.IsValid())
	{
		return 0;
	}
	const FNiagaraSystemInstance* SysInst = Controller->GetSystemInstance_Unsafe();
	if (!SysInst)
	{
		return 0;
	}
	int32 Total = 0;
	for (const FNiagaraEmitterInstanceRef& Emitter : SysInst->GetEmitters())
	{
		Total += Emitter->GetNumParticles();
	}
	return Total;
}

FString UUSCTechEvalLibrary::GetNiagaraDiagnosticString(UNiagaraComponent* Component)
{
	if (!Component)
	{
		return TEXT("Component=null");
	}
	FNiagaraSystemInstanceControllerConstPtr Controller = Component->GetSystemInstanceController();
	if (!Controller.IsValid())
	{
		return FString::Printf(TEXT("Active=%d Controller=null"), Component->IsActive() ? 1 : 0);
	}
	const FNiagaraSystemInstance* SysInst = Controller->GetSystemInstance_Unsafe();
	if (!SysInst)
	{
		return FString::Printf(TEXT("Active=%d SysInst=null"), Component->IsActive() ? 1 : 0);
	}
	FString Out = FString::Printf(
		TEXT("Active=%d Complete=%d NumEmitters=%d"),
		Component->IsActive() ? 1 : 0,
		SysInst->IsComplete() ? 1 : 0,
		SysInst->GetEmitters().Num());
	for (const FNiagaraEmitterInstanceRef& Emitter : SysInst->GetEmitters())
	{
		Out += FString::Printf(
			TEXT(" [%s:state=%d,particles=%d]"),
			*Emitter->GetEmitterHandle().GetName().ToString(),
			static_cast<int32>(Emitter->GetExecutionState()),
			Emitter->GetNumParticles());
	}
	return Out;
}

#if WITH_EDITOR
namespace
{
	template <typename T>
	void SetGraphDefaultValue(UNiagaraGraph* Graph, const FName& VarName, const FNiagaraTypeDefinition& TypeDef, T Value)
	{
		if (UNiagaraScriptVariable* ScriptVariable = Graph->GetScriptVariable(VarName))
		{
			FNiagaraVariable Var(TypeDef, FName("Var"));
			Var.SetValue(Value);
			ScriptVariable->DefaultMode = ENiagaraDefaultMode::Value;
			ScriptVariable->SetDefaultValueData(Var.GetData());
		}
	}
	bool SaveAssetPackage(UObject* Asset)
	{
		if (!Asset)
		{
			return false;
		}
		UPackage* Pkg = Asset->GetOutermost();
		Pkg->MarkPackageDirty();
		const FString Filename = FPackageName::LongPackageNameToFilename(Pkg->GetName(), FPackageName::GetAssetPackageExtension());
		FSavePackageArgs Args;
		Args.TopLevelFlags = RF_Public | RF_Standalone;
		Args.Error = GWarn;
		return UPackage::SavePackage(Pkg, Asset, *Filename, Args);
	}

	UEdGraphNode* FindNodeByClassName(UNiagaraGraph* Graph, const TCHAR* ClassName)
	{
		for (UEdGraphNode* Node : Graph->Nodes)
		{
			if (Node && Node->GetClass()->GetName() == ClassName)
			{
				return Node;
			}
		}
		return nullptr;
	}

	UNiagaraScript* CreateOrResetModuleScript(const FString& FolderPath, const FString& AssetName)
	{
		const FString FullPath = FolderPath / AssetName;
		const FString ObjectPath = FullPath + TEXT(".") + AssetName;
		if (UNiagaraScript* Existing = LoadObject<UNiagaraScript>(nullptr, *ObjectPath))
		{
			return Existing;
		}
		IAssetTools& AssetTools = FModuleManager::LoadModuleChecked<FAssetToolsModule>("AssetTools").Get();
		UNiagaraModuleScriptFactory* Factory = NewObject<UNiagaraModuleScriptFactory>();
		UNiagaraScript* Script = Cast<UNiagaraScript>(AssetTools.CreateAsset(AssetName, FolderPath, UNiagaraScript::StaticClass(), Factory));
		if (!Script)
		{
			return nullptr;
		}
		if (FVersionedNiagaraScriptData* ScriptData = Script->GetLatestScriptData())
		{
			ScriptData->LibraryVisibility = ENiagaraScriptLibraryVisibility::Library;
		}
		return Script;
	}
}
#endif

UNiagaraDataChannelAsset* UUSCTechEvalLibrary::CreateOrUpdateWheelSplashNDC(const FString& FolderPath, const FString& AssetName)
{
#if WITH_EDITOR
	const FString FullPath = FolderPath / AssetName;
	const FString ObjectPath = FullPath + TEXT(".") + AssetName;
	UNiagaraDataChannelAsset* Asset = LoadObject<UNiagaraDataChannelAsset>(nullptr, *ObjectPath);
	if (!Asset)
	{
		IAssetTools& AssetTools = FModuleManager::LoadModuleChecked<FAssetToolsModule>("AssetTools").Get();
		UNiagaraDataChannelAssetFactoryNew* Factory = NewObject<UNiagaraDataChannelAssetFactoryNew>();
		Asset = Cast<UNiagaraDataChannelAsset>(AssetTools.CreateAsset(AssetName, FolderPath, UNiagaraDataChannelAsset::StaticClass(), Factory));
	}
	if (!Asset)
	{
		UE_LOG(LogTemp, Error, TEXT("USCTechEval: Failed to create UNiagaraDataChannelAsset at %s"), *FullPath);
		return nullptr;
	}

	Asset->Modify();
	FObjectProperty* DataChannelProp = FindFProperty<FObjectProperty>(UNiagaraDataChannelAsset::StaticClass(), TEXT("DataChannel"));
	if (!DataChannelProp)
	{
		UE_LOG(LogTemp, Error, TEXT("USCTechEval: Could not reflect UNiagaraDataChannelAsset::DataChannel"));
		return nullptr;
	}

	UNiagaraDataChannel* Channel = Cast<UNiagaraDataChannel>(DataChannelProp->GetObjectPropertyValue_InContainer(Asset));
	if (!Channel || !Channel->IsA<UNiagaraDataChannel_Global>())
	{
		Channel = NewObject<UNiagaraDataChannel_Global>(Asset, TEXT("WheelSplashGlobalChannel"), RF_Transactional | RF_Public);
		DataChannelProp->SetObjectPropertyValue_InContainer(Asset, Channel);
	}

	FArrayProperty* VarsProp = FindFProperty<FArrayProperty>(UNiagaraDataChannel::StaticClass(), TEXT("ChannelVariables"));
	if (!VarsProp)
	{
		UE_LOG(LogTemp, Error, TEXT("USCTechEval: Could not reflect UNiagaraDataChannel::ChannelVariables"));
		return nullptr;
	}

	TArray<FNiagaraDataChannelVariable>* VarsPtr = VarsProp->ContainerPtrToValuePtr<TArray<FNiagaraDataChannelVariable>>(Channel);
	Channel->Modify();
	VarsPtr->Reset();

	auto AddVar = [VarsPtr](const TCHAR* Name, const FNiagaraTypeDefinition& TypeDef)
	{
		FNiagaraDataChannelVariable Var;
		Var.SetName(FName(Name));
		Var.SetType(FNiagaraDataChannelVariable::ToDataChannelType(TypeDef));
		Var.Version = FGuid::NewGuid();
		VarsPtr->Add(Var);
	};

	AddVar(TEXT("Position"), FNiagaraTypeDefinition::GetPositionDef());
	AddVar(TEXT("Velocity"), FNiagaraTypeDefinition::GetVec3Def());
	AddVar(TEXT("WaterDepth"), FNiagaraTypeDefinition::GetFloatDef());
	AddVar(TEXT("WheelSpeed"), FNiagaraTypeDefinition::GetFloatDef());
	AddVar(TEXT("WheelIndex"), FNiagaraTypeDefinition::GetIntDef());
	AddVar(TEXT("SpawnCount"), FNiagaraTypeDefinition::GetIntDef());
	AddVar(TEXT("SheetCount"), FNiagaraTypeDefinition::GetIntDef());
	AddVar(TEXT("DropletCount"), FNiagaraTypeDefinition::GetIntDef());
	AddVar(TEXT("MistCount"), FNiagaraTypeDefinition::GetIntDef());
	AddVar(TEXT("SizeScale"), FNiagaraTypeDefinition::GetFloatDef());
	AddVar(TEXT("OpacityScale"), FNiagaraTypeDefinition::GetFloatDef());
	AddVar(TEXT("SpreadSpeed"), FNiagaraTypeDefinition::GetFloatDef());
	AddVar(TEXT("WindVelocity"), FNiagaraTypeDefinition::GetVec3Def());

	FPropertyChangedEvent ChannelEvt(VarsProp);
	Channel->PostEditChangeProperty(ChannelEvt);
	FPropertyChangedEvent AssetEvt(DataChannelProp);
	Asset->PostEditChangeProperty(AssetEvt);

	SaveAssetPackage(Asset);
	return Asset;
#else
	return nullptr;
#endif
}

TArray<UNiagaraScript*> UUSCTechEvalLibrary::CreateWheelSplashNDCModules(
	const FString& FolderPath,
	UNiagaraDataChannelAsset* ChannelAsset,
	bool bUseConditionalSpawn)
{
	TArray<UNiagaraScript*> Result;
#if WITH_EDITOR
	using namespace UE::Niagara::Wizard;

	UClass* ReadDIClass = FindFirstObject<UClass>(TEXT("NiagaraDataInterfaceDataChannelRead"), EFindFirstObjectOptions::EnsureIfAmbiguous);
	if (!ReadDIClass || !ChannelAsset || !ChannelAsset->Get())
	{
		UE_LOG(LogTemp, Error, TEXT("USCTechEval: Missing NiagaraDataInterfaceDataChannelRead class or ChannelAsset"));
		return Result;
	}

	const FNiagaraTypeDefinition ReadDIType(ReadDIClass);

	auto HasFunctionCallNode = [](UNiagaraGraph* Graph) -> bool
	{
		return Graph && FindNodeByClassName(Graph, TEXT("NiagaraNodeFunctionCall")) != nullptr;
	};

	auto BuildSpawnModule = [&](const TCHAR* AssetName, const FName& CountVarName, int32 MaxClamp, bool bConditional) -> UNiagaraScript*
	{
		UNiagaraScript* SpawnScript = CreateOrResetModuleScript(FolderPath, AssetName);
		if (!SpawnScript)
		{
			return nullptr;
		}
		if (FVersionedNiagaraScriptData* Data = SpawnScript->GetLatestScriptData())
		{
			Data->ModuleUsageBitmask = (1 << static_cast<int32>(ENiagaraScriptUsage::EmitterUpdateScript));
		}
		if (UNiagaraScriptSource* Source = Cast<UNiagaraScriptSource>(SpawnScript->GetLatestSource()))
		{
			UNiagaraGraph* Graph = Source->NodeGraph;
			// Idempotent guard: if already wired, just refresh the VarName specifier cleanly.
			if (UNiagaraNodeFunctionCall* ExistingFn = Cast<UNiagaraNodeFunctionCall>(FindNodeByClassName(Graph, TEXT("NiagaraNodeFunctionCall"))))
			{
				if (!bConditional)
				{
					FString TypeStr;
					FNiagaraTypeDefinition IntDef = FNiagaraTypeDefinition::GetIntDef();
					FNiagaraTypeDefinition::StaticStruct()->ExportText(TypeStr, &IntDef, nullptr, nullptr, PPF_None, nullptr);
					ExistingFn->Modify();
					ExistingFn->FunctionSpecifiers.FindOrAdd(FName("VarName")) = CountVarName;
					ExistingFn->FunctionSpecifiers.FindOrAdd(FName("VarType")) = FName(*TypeStr);
					Graph->NotifyGraphChanged();
				}
				SaveAssetPackage(SpawnScript);
				return SpawnScript;
			}

			const UEdGraphSchema* Schema = Graph->GetSchema();
			auto* MapGet = reinterpret_cast<UNiagaraNodeParameterMapGet*>(FindNodeByClassName(Graph, TEXT("NiagaraNodeParameterMapGet")));
			UEdGraphNode* MapSetNode = FindNodeByClassName(Graph, TEXT("NiagaraNodeParameterMapSet"));
			UNiagaraNodeInput* InputNode = Cast<UNiagaraNodeInput>(FindNodeByClassName(Graph, TEXT("NiagaraNodeInput")));
			UNiagaraNodeOutput* OutputNode = Cast<UNiagaraNodeOutput>(FindNodeByClassName(Graph, TEXT("NiagaraNodeOutput")));
			if (MapSetNode)
			{
				Graph->RemoveNode(MapSetNode);
			}

			const FName SpawnFnName = bConditional ? FName("SpawnConditional") : FName("SpawnDirect");
			if (InputNode && OutputNode && MapGet)
			if (UNiagaraNodeFunctionCall* SpawnFn = Utilities::CreateDataInterfaceFunctionNode(ReadDIClass, SpawnFnName, Graph))
			{
				UEdGraphPin* DIPin = Utilities::AddReadParameterPin(ReadDIType, FName("Data Channel"), MapGet);
				SpawnFn->AutowireNewNode(DIPin);
				const bool bExecIn = Schema->TryCreateConnection(InputNode->GetOutputPin(0), SpawnFn->GetInputPin(0));
				const bool bExecOut = Schema->TryCreateConnection(SpawnFn->GetOutputPin(0), OutputNode->GetInputPin(0));
				UEdGraphNode* MapGetNode = reinterpret_cast<UEdGraphNode*>(MapGet);
				if (UEdGraphPin* MapGetIn = MapGetNode->FindPin(TEXT("ParameterMap"), EGPD_Input))
				{
					if (MapGetIn->LinkedTo.IsEmpty())
					{
						InputNode->GetOutputPin(0)->MakeLinkTo(MapGetIn);
					}
				}
				Utilities::SetDefaultBinding(Graph, DIPin->PinName, FName("Emitter.SpawnDataChannel"));

				if (UEdGraphPin* EnableInput = SpawnFn->FindPin(FName("Enable"), EGPD_Input))
				{
					UEdGraphPin* EnablePin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition::GetBoolDef(), FName("Spawn Enabled"), MapGet);
					SetGraphDefaultValue(Graph, EnablePin->PinName, FNiagaraTypeDefinition::GetBoolDef(), FNiagaraBool(true));
					Schema->TryCreateConnection(EnablePin, EnableInput);
				}
				if (UEdGraphPin* EmitterIDInput = SpawnFn->FindPin(FName("Emitter ID"), EGPD_Input))
				{
					UEdGraphPin* EmitterIDPin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition(FNiagaraEmitterID::StaticStruct()), FName("Emitter ID"), MapGet);
					Schema->TryCreateConnection(EmitterIDPin, EmitterIDInput);
					Utilities::SetDefaultBinding(Graph, EmitterIDPin->PinName, SYS_PARAM_ENGINE_EMITTER_ID.GetName());
				}
				if (UEdGraphPin* ModeInput = SpawnFn->FindPin(FName("Mode"), EGPD_Input))
				{
					if (UEnum* SpawnModeEnum = FindFirstObject<UEnum>(TEXT("ENDIDataChannelSpawnMode"), EFindFirstObjectOptions::EnsureIfAmbiguous))
					{
						const FNiagaraTypeDefinition ModeType(SpawnModeEnum);
						UEdGraphPin* ModePin = Utilities::AddReadParameterPin(ModeType, FName("Spawn Mode"), MapGet);
						SetGraphDefaultValue(Graph, ModePin->PinName, ModeType, static_cast<int32>(1));
						Schema->TryCreateConnection(ModePin, ModeInput);
					}
				}
				if (UEdGraphPin* OpInput = SpawnFn->FindPin(FName("Operator"), EGPD_Input))
				{
					if (UEnum* OpEnum = FindFirstObject<UEnum>(TEXT("ENiagaraConditionalOperator"), EFindFirstObjectOptions::EnsureIfAmbiguous))
					{
						const FNiagaraTypeDefinition OpType(OpEnum);
						UEdGraphPin* OpPin = Utilities::AddReadParameterPin(OpType, FName("Comparison Operator"), MapGet);
						SetGraphDefaultValue(Graph, OpPin->PinName, OpType, static_cast<int32>(0));
						Schema->TryCreateConnection(OpPin, OpInput);
					}
				}
				if (UEdGraphPin* MinInput = SpawnFn->FindPin(bConditional ? FName("Min Spawn Count") : FName("ClampMin"), EGPD_Input))
				{
					UEdGraphPin* MinPin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition::GetIntDef(), FName("Min Count"), MapGet);
					SetGraphDefaultValue(Graph, MinPin->PinName, FNiagaraTypeDefinition::GetIntDef(), bConditional ? 14 : 0);
					Schema->TryCreateConnection(MinPin, MinInput);
				}
				if (UEdGraphPin* MaxInput = SpawnFn->FindPin(bConditional ? FName("Max Spawn Count") : FName("ClampMax"), EGPD_Input))
				{
					UEdGraphPin* MaxPin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition::GetIntDef(), FName("Max Count"), MapGet);
					SetGraphDefaultValue(Graph, MaxPin->PinName, FNiagaraTypeDefinition::GetIntDef(), MaxClamp);
					Schema->TryCreateConnection(MaxPin, MaxInput);
				}

				if (!bConditional)
				{
					if (UEdGraphPin* ScaleMinInput = SpawnFn->FindPin(FName("RandomScaleMin"), EGPD_Input))
					{
						UEdGraphPin* ScaleMinPin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition::GetFloatDef(), FName("Random Scale Min"), MapGet);
						SetGraphDefaultValue(Graph, ScaleMinPin->PinName, FNiagaraTypeDefinition::GetFloatDef(), 1.0f);
						Schema->TryCreateConnection(ScaleMinPin, ScaleMinInput);
					}
					if (UEdGraphPin* ScaleMaxInput = SpawnFn->FindPin(FName("RandomScaleMax"), EGPD_Input))
					{
						UEdGraphPin* ScaleMaxPin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition::GetFloatDef(), FName("Random Scale Max"), MapGet);
						SetGraphDefaultValue(Graph, ScaleMaxPin->PinName, FNiagaraTypeDefinition::GetFloatDef(), 1.0f);
						Schema->TryCreateConnection(ScaleMaxPin, ScaleMaxInput);
					}

					FString TypeStr;
					FNiagaraTypeDefinition IntDef = FNiagaraTypeDefinition::GetIntDef();
					FNiagaraTypeDefinition::StaticStruct()->ExportText(TypeStr, &IntDef, nullptr, nullptr, PPF_None, nullptr);
					SpawnFn->Modify();
					SpawnFn->FunctionSpecifiers.FindOrAdd(FName("VarName")) = CountVarName;
					SpawnFn->FunctionSpecifiers.FindOrAdd(FName("VarType")) = FName(*TypeStr);
				}

				UE_LOG(LogTemp, Log, TEXT("USCTechEval: %s (%s -> %s) wired execIn=%d execOut=%d"),
					AssetName, *SpawnFnName.ToString(), *CountVarName.ToString(), bExecIn ? 1 : 0, bExecOut ? 1 : 0);
			}
			Graph->NotifyGraphChanged();
		}
		SaveAssetPackage(SpawnScript);
		return SpawnScript;
	};

	// ------------------------------------------------------------------
	// 1. NM_InitWheelSplashNDC (Emitter Spawn): binds Data Channel -> Emitter.SpawnDataChannel
	// ------------------------------------------------------------------
	if (UNiagaraScript* InitScript = CreateOrResetModuleScript(FolderPath, TEXT("NM_InitWheelSplashNDC")))
	{
		if (FVersionedNiagaraScriptData* Data = InitScript->GetLatestScriptData())
		{
			Data->ModuleUsageBitmask = (1 << static_cast<int32>(ENiagaraScriptUsage::EmitterSpawnScript));
		}
		if (UNiagaraScriptSource* Source = Cast<UNiagaraScriptSource>(InitScript->GetLatestSource()))
		{
			UNiagaraGraph* Graph = Source->NodeGraph;
			const UEdGraphSchema* Schema = Graph->GetSchema();
			auto* MapGet = reinterpret_cast<UNiagaraNodeParameterMapGet*>(FindNodeByClassName(Graph, TEXT("NiagaraNodeParameterMapGet")));
			auto* MapSet = reinterpret_cast<UNiagaraNodeParameterMapSet*>(FindNodeByClassName(Graph, TEXT("NiagaraNodeParameterMapSet")));
			UEdGraphNode* MapGetNode = reinterpret_cast<UEdGraphNode*>(MapGet);
			const bool bAlreadyWired = MapGetNode && MapGetNode->FindPin(FName("Data Channel"), EGPD_Output) != nullptr;
			if (MapGet && MapSet && !bAlreadyWired)
			{
				UEdGraphPin* InPin = Utilities::AddReadParameterPin(ReadDIType, FName("Data Channel"), MapGet);
				UEdGraphPin* OutPin = Utilities::AddWriteParameterPin(ReadDIType, FName("Emitter.SpawnDataChannel"), MapSet);
				if (InPin && OutPin)
				{
					Schema->TryCreateConnection(InPin, OutPin);
				}
				Graph->NotifyGraphChanged();
			}
		}
		SaveAssetPackage(InitScript);
		Result.Add(InitScript);
	}

	// ------------------------------------------------------------------
	// 2. Per-layer Emitter Update Spawn modules (legacy + Sheets / Droplets / Mist)
	// ------------------------------------------------------------------
	if (UNiagaraScript* S0 = BuildSpawnModule(TEXT("NM_SpawnWheelSplashNDC"), FName("SpawnCount"), bUseConditionalSpawn ? 28 : 64, bUseConditionalSpawn))
	{
		Result.Add(S0);
	}
	if (UNiagaraScript* S1 = BuildSpawnModule(TEXT("NM_SpawnWheelSplashSheets"), FName("SheetCount"), 32, false))
	{
		Result.Add(S1);
	}
	if (UNiagaraScript* S2 = BuildSpawnModule(TEXT("NM_SpawnWheelSplashDroplets"), FName("DropletCount"), 48, false))
	{
		Result.Add(S2);
	}
	if (UNiagaraScript* S3 = BuildSpawnModule(TEXT("NM_SpawnWheelSplashMist"), FName("MistCount"), 24, false))
	{
		Result.Add(S3);
	}

	// ------------------------------------------------------------------
	// 3. NM_ReadWheelSplashV2 (Particle Spawn): reads all 13 typed NDC payload variables -> Particles.*
	// ------------------------------------------------------------------
	if (UNiagaraScript* ReadScript = CreateOrResetModuleScript(FolderPath, TEXT("NM_ReadWheelSplashV2")))
	{
		if (FVersionedNiagaraScriptData* Data = ReadScript->GetLatestScriptData())
		{
			Data->ModuleUsageBitmask = (1 << static_cast<int32>(ENiagaraScriptUsage::ParticleSpawnScript));
		}
		if (UNiagaraScriptSource* Source = Cast<UNiagaraScriptSource>(ReadScript->GetLatestSource()))
		{
			UNiagaraGraph* Graph = Source->NodeGraph;
			if (!HasFunctionCallNode(Graph))
			{
				const UEdGraphSchema* Schema = Graph->GetSchema();
				auto* MapGet = reinterpret_cast<UNiagaraNodeParameterMapGet*>(FindNodeByClassName(Graph, TEXT("NiagaraNodeParameterMapGet")));
				auto* MapSet = reinterpret_cast<UNiagaraNodeParameterMapSet*>(FindNodeByClassName(Graph, TEXT("NiagaraNodeParameterMapSet")));

				UNiagaraNodeFunctionCall* SpawnDataFn = Utilities::CreateDataInterfaceFunctionNode(ReadDIClass, FName("GetNDCSpawnData"), Graph);
				UNiagaraNodeFunctionCall* ReadFn = Utilities::CreateDataInterfaceFunctionNode(ReadDIClass, FName("Read"), Graph);

				if (SpawnDataFn && ReadFn && MapGet && MapSet)
				{
					UEdGraphPin* DIPin = Utilities::AddReadParameterPin(ReadDIType, FName("Data Channel"), MapGet);
					SpawnDataFn->AutowireNewNode(DIPin);
					ReadFn->AutowireNewNode(DIPin);
					Utilities::SetDefaultBinding(Graph, DIPin->PinName, FName("Emitter.SpawnDataChannel"));

					if (UEdGraphPin* EmitterIDInput = SpawnDataFn->FindPin(FName("Emitter ID"), EGPD_Input))
					{
						UEdGraphPin* EmitterIDPin = Utilities::AddReadParameterPin(FNiagaraTypeDefinition(FNiagaraEmitterID::StaticStruct()), FName("Emitter ID"), MapGet);
						Schema->TryCreateConnection(EmitterIDPin, EmitterIDInput);
						Utilities::SetDefaultBinding(Graph, EmitterIDPin->PinName, SYS_PARAM_ENGINE_EMITTER_ID.GetName());
					}

					if (UNiagaraNodeOp* ExecIndexNode = Utilities::CreateOpNode(FName("Util::ExecIndex"), Graph))
					{
						if (UEdGraphPin* ExecInput = SpawnDataFn->FindPin(FName("Spawned Particle Exec Index"), EGPD_Input))
						{
							Schema->TryCreateConnection(ExecIndexNode->Pins[0], ExecInput);
						}
					}

					UEdGraphPin* IdxOut = SpawnDataFn->FindPin(FName("NDC Index"), EGPD_Output);
					if (!IdxOut)
					{
						IdxOut = SpawnDataFn->GetOutputPin(0);
					}
					UEdGraphPin* IdxIn = ReadFn->FindPin(FName("Index"), EGPD_Input);
					if (!IdxIn)
					{
						IdxIn = ReadFn->GetInputPin(1);
					}
					if (IdxOut && IdxIn)
					{
						Schema->TryCreateConnection(IdxOut, IdxIn);
					}

					if (UEdGraphPin* SuccessOut = ReadFn->FindPin(FName("Success"), EGPD_Output))
					{
						UEdGraphPin* SuccessSet = Utilities::AddWriteParameterPin(FNiagaraTypeDefinition::GetBoolDef(), FName("Particles.ReadSuccess"), MapSet);
						if (SuccessSet)
						{
							Schema->TryCreateConnection(SuccessOut, SuccessSet);
						}
					}

					UEdGraphPin* AddOutPin = nullptr;
					for (UEdGraphPin* P : ReadFn->Pins)
					{
						if (P && P->Direction == EGPD_Output && P->PinType.PinCategory == UEdGraphSchema_Niagara::PinCategoryMisc)
						{
							AddOutPin = P;
							break;
						}
					}

					int32 WiredVars = 0;
					for (const FNiagaraDataChannelVariable& Var : ChannelAsset->Get()->GetVariables())
					{
						FNiagaraTypeDefinition SwcType = Var.GetType();
						if (!SwcType.IsEnum())
						{
							SwcType = FNiagaraTypeDefinition(FNiagaraTypeHelper::GetSWCStruct(Var.GetType().GetScriptStruct()));
						}
						ReadFn->Signature.Outputs.Add(FNiagaraVariable(SwcType, Var.GetName()));
						const FEdGraphPinType PinType = UEdGraphSchema_Niagara::TypeDefinitionToPinType(SwcType);
						UEdGraphPin* ReadOutPin = ReadFn->CreatePin(EGPD_Output, PinType, Var.GetName());
						UEdGraphPin* SetPin = Utilities::AddWriteParameterPin(SwcType, FName(FString(TEXT("Particles.")) + Var.GetName().ToString()), MapSet);
						if (ReadOutPin && SetPin)
						{
							if (Schema->TryCreateConnection(ReadOutPin, SetPin))
							{
								WiredVars++;
							}
						}
					}
					if (AddOutPin)
					{
						ReadFn->Pins.Remove(AddOutPin);
						ReadFn->Pins.Add(AddOutPin);
					}
					UE_LOG(LogTemp, Log, TEXT("USCTechEval: Wired %d NDC variable outputs in NM_ReadWheelSplashV2"), WiredVars);
				}
				Graph->NotifyGraphChanged();
			}
		}
		SaveAssetPackage(ReadScript);
		Result.Add(ReadScript);
	}
#endif
	return Result;
}

int32 UUSCTechEvalLibrary::BindDataChannelToSystem(UNiagaraSystem* System, UNiagaraDataChannelAsset* ChannelAsset, bool bReadCurrentFrame)
{
	int32 BoundCount = 0;
#if WITH_EDITOR
	if (!System || !ChannelAsset)
	{
		return 0;
	}
	UClass* ReadDIClass = FindFirstObject<UClass>(TEXT("NiagaraDataInterfaceDataChannelRead"), EFindFirstObjectOptions::EnsureIfAmbiguous);
	if (!ReadDIClass)
	{
		return 0;
	}
	FObjectProperty* ChannelProp = FindFProperty<FObjectProperty>(ReadDIClass, TEXT("Channel"));
	FBoolProperty* ReadCurrProp = FindFProperty<FBoolProperty>(ReadDIClass, TEXT("bReadCurrentFrame"));
	FBoolProperty* UpdateTickProp = FindFProperty<FBoolProperty>(ReadDIClass, TEXT("bUpdateSourceDataEveryTick"));
	FBoolProperty* AutoLinkProp = FindFProperty<FBoolProperty>(ReadDIClass, TEXT("bAutoLinkToSpawningNDC"));

	ForEachObjectWithOuter(System, [&](UObject* Obj)
	{
		if (Obj && Obj->IsA(ReadDIClass))
		{
			Obj->Modify();
			if (ChannelProp) { ChannelProp->SetObjectPropertyValue_InContainer(Obj, ChannelAsset); }
			if (ReadCurrProp) { ReadCurrProp->SetPropertyValue_InContainer(Obj, bReadCurrentFrame); }
			if (UpdateTickProp) { UpdateTickProp->SetPropertyValue_InContainer(Obj, true); }
			if (AutoLinkProp) { AutoLinkProp->SetPropertyValue_InContainer(Obj, false); }
			FPropertyChangedEvent Evt(ChannelProp);
			Obj->PostEditChangeProperty(Evt);
			BoundCount++;
		}
	});

	if (BoundCount > 0)
	{
		System->Modify();
		System->RequestCompile(false);
		System->WaitForCompilationComplete();
		SaveAssetPackage(System);
	}
#endif
	return BoundCount;
}

bool UUSCTechEvalLibrary::SetNiagaraSystemFixedBounds(UNiagaraSystem* System, FVector MinCm, FVector MaxCm)
{
#if WITH_EDITOR
	if (!System)
	{
		return false;
	}
	System->Modify();
	System->bFixedBounds = true;
	System->SetFixedBounds(FBox(MinCm, MaxCm));
	System->PostEditChange();
	return SaveAssetPackage(System);
#else
	return false;
#endif
}
