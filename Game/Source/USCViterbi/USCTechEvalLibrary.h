#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "USCTechEvalLibrary.generated.h"

class UNiagaraComponent;
class UNiagaraDataChannelAsset;
class UNiagaraScript;
class UNiagaraSystem;

/**
 * Utilities for the UE 5.9 A/B technical evaluation prototypes:
 *  - Exact RHI GPU frame time readout (ms)
 *  - Dynamic Wind global subsystem configuration
 *  - Editor-only Niagara Data Channel asset & NDC reader module generation
 */
UCLASS()
class USCVITERBI_API UUSCTechEvalLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Returns the latest measured GPU frame time in milliseconds via RHIGetGPUFrameCycles(0). */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval")
	static float GetGPUFrameTimeMs();

	/** Updates UDynamicWindSubsystem parameters in the given world context (works in Editor and PIE). */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval", meta = (WorldContext = "WorldContextObject"))
	static bool ConfigureDynamicWind(
		UObject* WorldContextObject,
		FVector WindDirection,
		float WindSpeedMps = 6.5f,
		float WindAmplitude = 1.25f);

	/** Returns total active particle count across all emitters on a NiagaraComponent (game thread). */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval")
	static int32 GetNiagaraActiveParticleCount(UNiagaraComponent* Component);

	/** Returns a diagnostic summary of NiagaraComponent execution state and per-emitter particle counts. */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval")
	static FString GetNiagaraDiagnosticString(UNiagaraComponent* Component);

	/** Editor-only: creates or updates the wheel-splash UNiagaraDataChannelAsset with typed payload variables. */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval|Editor")
	static UNiagaraDataChannelAsset* CreateOrUpdateWheelSplashNDC(const FString& FolderPath, const FString& AssetName);

	/** Editor-only: builds the three NDC Niagara module scripts (Init, SpawnDirect/SpawnConditional, Read) for the given channel. */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval|Editor")
	static TArray<UNiagaraScript*> CreateWheelSplashNDCModules(
		const FString& FolderPath,
		UNiagaraDataChannelAsset* ChannelAsset,
		bool bUseConditionalSpawn = false);

	/** Editor-only: binds ChannelAsset onto every UNiagaraDataInterfaceDataChannelRead inside System and recompiles. */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval|Editor")
	static int32 BindDataChannelToSystem(UNiagaraSystem* System, UNiagaraDataChannelAsset* ChannelAsset, bool bReadCurrentFrame = false);

	/** Editor-only: sets large world-space fixed bounds on a NiagaraSystem so global NDC emitters never frustum-cull. */
	UFUNCTION(BlueprintCallable, Category = "USC|TechEval|Editor")
	static bool SetNiagaraSystemFixedBounds(UNiagaraSystem* System, FVector MinCm, FVector MaxCm);
};
