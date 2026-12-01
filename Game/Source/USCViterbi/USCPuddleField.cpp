#include "USCPuddleField.h"

#include "CollisionQueryParams.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TextureResource.h"

namespace
{
	struct FUSCPuddleGridData
	{
		bool bLoaded = false;
		FString District;
		int32 Width = 0;
		int32 Height = 0;
		double MinXCm = 0.0;
		double MinYCm = 0.0;
		double SizeXCm = 1.0;
		double SizeYCm = 1.0;
		TArray<uint8> RGBA; // 4 bytes per pixel: R=HydroPotential, G=DirectRain, B=SurfaceWetFactor, A=SurfaceClass

		FLinearColor SampleBilinear(double WorldXCm, double WorldYCm) const
		{
			if (!bLoaded || Width <= 0 || Height <= 0 || SizeXCm <= 1.0 || SizeYCm <= 1.0)
			{
				return FLinearColor(0.0f, 1.0f, 1.0f, 0.0f);
			}
			const double U = FMath::Clamp((WorldXCm - MinXCm) / SizeXCm, 0.0, 1.0);
			const double V = FMath::Clamp((WorldYCm - MinYCm) / SizeYCm, 0.0, 1.0);

			const double Fx = FMath::Clamp(U * Width - 0.5, 0.0, static_cast<double>(Width - 1));
			const double Fy = FMath::Clamp(V * Height - 0.5, 0.0, static_cast<double>(Height - 1));
			const int32 X0 = FMath::FloorToInt(Fx);
			const int32 Y0 = FMath::FloorToInt(Fy);
			const int32 X1 = FMath::Min(X0 + 1, Width - 1);
			const int32 Y1 = FMath::Min(Y0 + 1, Height - 1);
			const float Tx = static_cast<float>(Fx - X0);
			const float Ty = static_cast<float>(Fy - Y0);

			auto Read = [this](int32 X, int32 Y) -> FLinearColor
			{
				const int32 Offset = (Y * Width + X) * 4;
				constexpr float Inv = 1.0f / 255.0f;
				return FLinearColor(
					RGBA[Offset + 0] * Inv,
					RGBA[Offset + 1] * Inv,
					RGBA[Offset + 2] * Inv,
					RGBA[Offset + 3] * Inv);
			};

			const FLinearColor C00 = Read(X0, Y0);
			const FLinearColor C10 = Read(X1, Y0);
			const FLinearColor C01 = Read(X0, Y1);
			const FLinearColor C11 = Read(X1, Y1);
			const FLinearColor Top = FMath::Lerp(C00, C10, Tx);
			const FLinearColor Bot = FMath::Lerp(C01, C11, Tx);
			return FMath::Lerp(Top, Bot, Ty);
		}
		FLinearColor SampleNearest(double WorldXCm, double WorldYCm) const
		{
			if (!bLoaded || Width <= 0 || Height <= 0 || SizeXCm <= 1.0 || SizeYCm <= 1.0)
			{
				return FLinearColor(0.0f, 1.0f, 1.0f, 0.0f);
			}
			const double U = FMath::Clamp((WorldXCm - MinXCm) / SizeXCm, 0.0, 0.999999);
			const double V = FMath::Clamp((WorldYCm - MinYCm) / SizeYCm, 0.0, 0.999999);
			const int32 X = FMath::Clamp(FMath::FloorToInt(U * Width), 0, Width - 1);
			const int32 Y = FMath::Clamp(FMath::FloorToInt(V * Height), 0, Height - 1);
			const int32 Offset = (Y * Width + X) * 4;
			constexpr float Inv = 1.0f / 255.0f;
			return FLinearColor(
				RGBA[Offset + 0] * Inv,
				RGBA[Offset + 1] * Inv,
				RGBA[Offset + 2] * Inv,
				RGBA[Offset + 3] * Inv);
		}
	};

	FUSCPuddleGridData GPuddleGrid;
	FUSCPuddleGridData GRainCeilingGrid;
	float GRuntimeWetnessWindXMps = 3.85f;  // Default SW ~230 deg, 6 m/s (matches overcast_rain)
	float GRuntimeWetnessWindYMps = -3.22f;

	// Exact shared PUD-03 v2 nearest-texel 8-band 3D roof-slab ray-march (matches M_BlkSurface & M_RainStreaks 1:1)
	float EvalSingleWindRayOpen(double WxCm, double WyCm, float WzCm, float SlopeX, float SlopeY)
	{
		if (!GRainCeilingGrid.bLoaded)
		{
			return 1.0f;
		}
		static constexpr float SampleH[8] = { 215.0f, 290.0f, 385.0f, 510.0f, 675.0f,  920.0f, 1320.0f, 2000.0f };
		static constexpr float BandMin[8] = {  40.0f, 252.0f, 337.0f, 447.0f, 592.0f,  797.0f, 1120.0f, 1660.0f };
		static constexpr float BandMax[8] = { 252.0f, 337.0f, 447.0f, 592.0f, 797.0f, 1120.0f, 1660.0f, 3900.0f };

		for (int32 K = 0; K < 8; ++K)
		{
			const double Qx = WxCm - static_cast<double>(SlopeX) * static_cast<double>(SampleH[K]);
			const double Qy = WyCm - static_cast<double>(SlopeY) * static_cast<double>(SampleH[K]);
			const FLinearColor C = GRainCeilingGrid.SampleNearest(Qx, Qy);
			if (C.A > 0.5f)
			{
				const float BotZ = C.R * 2800.0f - 200.0f;
				const float TopZ = C.G * 4000.0f - 200.0f;
				const float Lo = WzCm + BandMin[K];
				const float Hi = WzCm + BandMax[K];
				if (BotZ <= Hi && TopZ >= Lo)
				{
					return 0.0f;
				}
			}
		}
		return 1.0f;
	}

	bool LoadRainCeilingGridFromDisk(const FString& District)
	{
		const FString RepoRoot = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("..")));
		const FString BuildDir = FPaths::Combine(RepoRoot, TEXT("Data/City/build"), District);
		const FString MetaPath = FPaths::Combine(BuildDir, TEXT("rain_ceiling.json"));
		const FString BinPath = FPaths::Combine(BuildDir, TEXT("rain_ceiling.bin"));

		FString JsonStr;
		if (!FFileHelper::LoadFileToString(JsonStr, *MetaPath))
		{
			GRainCeilingGrid.bLoaded = false;
			return false;
		}
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			GRainCeilingGrid.bLoaded = false;
			return false;
		}
		// Only load v2 slab-encoded grids (BotZ in R, TopZ in G)
		FString Schema;
		if (!Root->TryGetStringField(TEXT("schema"), Schema) || !Schema.Contains(TEXT("v2_slab")))
		{
			GRainCeilingGrid.bLoaded = false;
			return false;
		}
		const int32 W = static_cast<int32>(Root->GetNumberField(TEXT("width")));
		const int32 H = static_cast<int32>(Root->GetNumberField(TEXT("height")));
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *BinPath) || Bytes.Num() != W * H * 4)
		{
			GRainCeilingGrid.bLoaded = false;
			return false;
		}
		GRainCeilingGrid.District = District;
		GRainCeilingGrid.Width = W;
		GRainCeilingGrid.Height = H;
		GRainCeilingGrid.MinXCm = Root->GetNumberField(TEXT("min_x_cm"));
		GRainCeilingGrid.MinYCm = Root->GetNumberField(TEXT("min_y_cm"));
		GRainCeilingGrid.SizeXCm = Root->GetNumberField(TEXT("size_x_cm"));
		GRainCeilingGrid.SizeYCm = Root->GetNumberField(TEXT("size_y_cm"));
		GRainCeilingGrid.RGBA = MoveTemp(Bytes);
		GRainCeilingGrid.bLoaded = true;
		return true;
	}

	float NoiseHash2D(float Ix, float Iy)
	{
		const float DotVal = Ix * 127.1f + Iy * 311.7f;
		const float S = FMath::Sin(DotVal) * 43758.5453f;
		return S - FMath::FloorToFloat(S);
	}

	float SmoothStep01(float Edge0, float Edge1, float X)
	{
		const float T = FMath::Clamp((X - Edge0) / FMath::Max(Edge1 - Edge0, 1e-6f), 0.0f, 1.0f);
		return T * T * (3.0f - 2.0f * T);
	}

	float SmoothNoise2D(float Xm, float Ym, float Freq)
	{
		const float Qx = Xm * Freq;
		const float Qy = Ym * Freq;
		const float Ix = FMath::FloorToFloat(Qx);
		const float Iy = FMath::FloorToFloat(Qy);
		float Fx = Qx - Ix;
		float Fy = Qy - Iy;
		Fx = Fx * Fx * (3.0f - 2.0f * Fx);
		Fy = Fy * Fy * (3.0f - 2.0f * Fy);
		const float A = NoiseHash2D(Ix, Iy);
		const float B = NoiseHash2D(Ix + 1.0f, Iy);
		const float C = NoiseHash2D(Ix, Iy + 1.0f);
		const float D = NoiseHash2D(Ix + 1.0f, Iy + 1.0f);
		return FMath::Lerp(FMath::Lerp(A, B, Fx), FMath::Lerp(C, D, Fx), Fy);
	}

	// Exact shared PUD-03 v3 3-field organic wind-coupled shelter hydrology (matches M_BlkSurface 1:1):
	//   OutDirectDrop = heavy/medium raindrop direct impact (governs puddle ripples & splashes)
	//   OutFineMist   = wide-spectrum fine drizzle & turbulent wind mist penetration
	void EvaluateDynamicWindFields(
		double WorldXCm,
		double WorldYCm,
		float WorldZCm,
		float WindXMps,
		float WindYMps,
		float& OutDirectDrop,
		float& OutFineMist)
	{
		if (!GRainCeilingGrid.bLoaded)
		{
			OutDirectDrop = 1.0f;
			OutFineMist = 1.0f;
			return;
		}

		// Smooth 2-octave world-space organic warp (+/- ~107 cm) dissolves any 66 cm grid stairs!
		const float Xm = static_cast<float>(WorldXCm * 0.01);
		const float Ym = static_cast<float>(WorldYCm * 0.01);
		const float W1x = SmoothNoise2D(Xm, Ym, 0.34f);
		const float W1y = SmoothNoise2D(Xm + 31.7f, Ym - 19.3f, 0.34f);
		const float W2x = SmoothNoise2D(Xm + 11.3f, Ym - 7.7f, 0.92f);
		const float W2y = SmoothNoise2D(Xm - 23.1f, Ym + 14.9f, 0.92f);
		const double WarpXCm = static_cast<double>((W1x - 0.5f) * 150.0f + (W2x - 0.5f) * 65.0f);
		const double WarpYCm = static_cast<double>((W1y - 0.5f) * 150.0f + (W2y - 0.5f) * 65.0f);

		constexpr float StreetFactor = 0.48f;
		constexpr float TerminalVz = 9.5f;
		FVector2D Slope(WindXMps * (StreetFactor / TerminalVz), WindYMps * (StreetFactor / TerminalVz));
		const float Len = Slope.Size();
		if (Len > 0.85f)
		{
			Slope *= (0.85f / Len);
		}
		FVector2D MistSlope = Slope * 1.65f;
		const float MistLen = MistSlope.Size();
		if (MistLen > 1.15f)
		{
			MistSlope *= (1.15f / MistLen);
		}

		// 4 inner heavy/medium drop rays (direct impact -> ripples & splashes)
		static constexpr float InnerRayOff[4][2]  = { {  0.105f,  0.042f }, { -0.105f, -0.042f }, {  0.042f, -0.105f }, { -0.042f,  0.105f } };
		static constexpr float InnerDiskOff[4][2] = { { 102.0f,   42.0f  }, { -102.0f,  -42.0f  }, {  42.0f,  -102.0f  }, { -42.0f,   102.0f  } };
		// 4 outer fine-drizzle & turbulent wind-mist rays (penetrates deeply under high narrow bridges, blocked by low/deep shelters)
		static constexpr float OuterRayOff[4][2]  = { {  0.275f,  0.115f }, { -0.275f, -0.115f }, {  0.115f, -0.275f }, { -0.115f,  0.275f } };
		static constexpr float OuterDiskOff[4][2] = { { 205.0f,   85.0f  }, { -205.0f,  -85.0f  }, {  85.0f,  -205.0f  }, { -85.0f,   205.0f  } };

		float DirectSum = 0.0f;
		for (int32 R = 0; R < 4; ++R)
		{
			DirectSum += 0.25f * EvalSingleWindRayOpen(
				WorldXCm + WarpXCm * 0.55 + InnerDiskOff[R][0],
				WorldYCm + WarpYCm * 0.55 + InnerDiskOff[R][1],
				WorldZCm,
				Slope.X + InnerRayOff[R][0],
				Slope.Y + InnerRayOff[R][1]);
		}

		float OuterSum = 0.0f;
		for (int32 R = 0; R < 4; ++R)
		{
			OuterSum += 0.25f * EvalSingleWindRayOpen(
				WorldXCm + WarpXCm + OuterDiskOff[R][0],
				WorldYCm + WarpYCm + OuterDiskOff[R][1],
				WorldZCm,
				MistSlope.X + OuterRayOff[R][0],
				MistSlope.Y + OuterRayOff[R][1]);
		}

		OutDirectDrop = FMath::Clamp(DirectSum, 0.0f, 1.0f);
		OutFineMist = FMath::Clamp(0.35f * DirectSum + 0.65f * OuterSum, 0.0f, 1.0f);
	}

	/** Fast O(W*H) separable masked box filter used to propagate road tire carry-over & sidewalk moisture under shelters. */
	void MaskedBoxBlur2D(const TArray<float>& InVal, const TArray<float>& InMask, int32 W, int32 H, int32 Radius, TArray<float>& Out)
	{
		const int32 NumPx = W * H;
		TArray<float> TmpVal;
		TArray<float> TmpW;
		TmpVal.SetNumZeroed(NumPx);
		TmpW.SetNumZeroed(NumPx);
		Out.SetNumZeroed(NumPx);

		// Horizontal sliding window
		for (int32 Y = 0; Y < H; ++Y)
		{
			const int32 Row = Y * W;
			double SumV = 0.0;
			double SumW = 0.0;
			for (int32 K = 0; K <= FMath::Min(Radius, W - 1); ++K)
			{
				const float M = InMask[Row + K];
				SumV += InVal[Row + K] * M;
				SumW += M;
			}
			for (int32 X = 0; X < W; ++X)
			{
				TmpVal[Row + X] = (SumW > 1e-4) ? static_cast<float>(SumV / SumW) : 0.0f;
				TmpW[Row + X] = (SumW > 1e-4) ? 1.0f : 0.0f;
				const int32 Rem = X - Radius;
				if (Rem >= 0)
				{
					const float M = InMask[Row + Rem];
					SumV -= InVal[Row + Rem] * M;
					SumW -= M;
				}
				const int32 Add = X + Radius + 1;
				if (Add < W)
				{
					const float M = InMask[Row + Add];
					SumV += InVal[Row + Add] * M;
					SumW += M;
				}
			}
		}

		// Vertical sliding window
		for (int32 X = 0; X < W; ++X)
		{
			double SumV = 0.0;
			double SumW = 0.0;
			for (int32 K = 0; K <= FMath::Min(Radius, H - 1); ++K)
			{
				const int32 Idx = K * W + X;
				const float M = TmpW[Idx];
				SumV += TmpVal[Idx] * M;
				SumW += M;
			}
			for (int32 Y = 0; Y < H; ++Y)
			{
				Out[Y * W + X] = (SumW > 1e-4) ? static_cast<float>(SumV / SumW) : 0.0f;
				const int32 Rem = Y - Radius;
				if (Rem >= 0)
				{
					const int32 Idx = Rem * W + X;
					const float M = TmpW[Idx];
					SumV -= TmpVal[Idx] * M;
					SumW -= M;
				}
				const int32 Add = Y + Radius + 1;
				if (Add < H)
				{
					const int32 Idx = Add * W + X;
					const float M = TmpW[Idx];
					SumV += TmpVal[Idx] * M;
					SumW += M;
				}
			}
		}
	}

	bool LoadPuddleFieldFromTextureFallback(const FString& District)
	{
		const TCHAR* TexPath = TEXT("/Game/USC/Weather/T_EQuad_PuddleShelterMask.T_EQuad_PuddleShelterMask");
		const TCHAR* MpcPath = TEXT("/Game/USC/Weather/MPC_WindRain.MPC_WindRain");

		UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, TexPath);
		if (!Tex)
		{
			return false;
		}

		double MinXCm = -34000.0;
		double MinYCm = -34000.0;
		double SizeXCm = 68000.0;
		double SizeYCm = 68000.0;
		if (UMaterialParameterCollection* Mpc = LoadObject<UMaterialParameterCollection>(nullptr, MpcPath))
		{
			for (const FCollectionScalarParameter& Param : Mpc->ScalarParameters)
			{
				if (Param.ParameterName == TEXT("PuddleMinXCm")) { MinXCm = Param.DefaultValue; }
				else if (Param.ParameterName == TEXT("PuddleMinYCm")) { MinYCm = Param.DefaultValue; }
				else if (Param.ParameterName == TEXT("PuddleSizeXCm")) { SizeXCm = Param.DefaultValue; }
				else if (Param.ParameterName == TEXT("PuddleSizeYCm")) { SizeYCm = Param.DefaultValue; }
			}
		}

		int32 W = 0;
		int32 H = 0;
		TArray<uint8> RGBA;

#if WITH_EDITORONLY_DATA
		if (Tex->Source.IsValid() && Tex->Source.GetFormat() == TSF_BGRA8)
		{
			W = Tex->Source.GetSizeX();
			H = Tex->Source.GetSizeY();
			TArray64<uint8> RawBGRA;
			if (Tex->Source.GetMipData(RawBGRA, 0) && RawBGRA.Num() == static_cast<int64>(W) * H * 4)
			{
				RGBA.SetNumUninitialized(W * H * 4);
				for (int32 i = 0; i < W * H; ++i)
				{
					const int32 Off = i * 4;
					RGBA[Off + 0] = RawBGRA[Off + 2];
					RGBA[Off + 1] = RawBGRA[Off + 1];
					RGBA[Off + 2] = RawBGRA[Off + 0];
					RGBA[Off + 3] = RawBGRA[Off + 3];
				}
			}
		}
#endif
		if (RGBA.IsEmpty())
		{
			FTexturePlatformData* PlatformData = Tex->GetPlatformData();
			if (PlatformData && PlatformData->Mips.Num() > 0 && PlatformData->PixelFormat == PF_B8G8R8A8)
			{
				const FTexture2DMipMap& Mip = PlatformData->Mips[0];
				W = Mip.SizeX;
				H = Mip.SizeY;
				if (const uint8* RawBGRA = static_cast<const uint8*>(Mip.BulkData.LockReadOnly()))
				{
					if (Mip.BulkData.GetBulkDataSize() >= static_cast<int64>(W) * H * 4)
					{
						RGBA.SetNumUninitialized(W * H * 4);
						for (int32 i = 0; i < W * H; ++i)
						{
							const int32 Off = i * 4;
							RGBA[Off + 0] = RawBGRA[Off + 2];
							RGBA[Off + 1] = RawBGRA[Off + 1];
							RGBA[Off + 2] = RawBGRA[Off + 0];
							RGBA[Off + 3] = RawBGRA[Off + 3];
						}
					}
					Mip.BulkData.Unlock();
				}
			}
		}

		if (W <= 0 || H <= 0 || RGBA.Num() != W * H * 4)
		{
			return false;
		}

		GPuddleGrid.District = District;
		GPuddleGrid.Width = W;
		GPuddleGrid.Height = H;
		GPuddleGrid.MinXCm = MinXCm;
		GPuddleGrid.MinYCm = MinYCm;
		GPuddleGrid.SizeXCm = SizeXCm;
		GPuddleGrid.SizeYCm = SizeYCm;
		GPuddleGrid.RGBA = MoveTemp(RGBA);
		GPuddleGrid.bLoaded = true;

		UE_LOG(LogTemp, Log, TEXT("USCPuddleField: loaded %dx%d fallback grid from T_EQuad_PuddleShelterMask bounds=(%.1f, %.1f) size=(%.1f, %.1f) cm"),
			W, H, MinXCm, MinYCm, SizeXCm, SizeYCm);
		return true;
	}

	bool TryLoadHydroPrior(
		const FString& BuildDir,
		int32 ExpectedW,
		int32 ExpectedH,
		float ExpectedMinXCm,
		float ExpectedMinYCm,
		float ExpectedSizeXCm,
		float ExpectedSizeYCm,
		TArray<uint8>& OutPriorRGBA)
	{
		const FString PriorMetaPath = FPaths::Combine(BuildDir, TEXT("puddle_hydro_prior.json"));
		const FString PriorBinPath = FPaths::Combine(BuildDir, TEXT("puddle_hydro_prior.bin"));

		FString JsonStr;
		if (!FFileHelper::LoadFileToString(JsonStr, *PriorMetaPath))
		{
			return false;
		}
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			return false;
		}
		const int32 PW = static_cast<int32>(Root->GetNumberField(TEXT("width")));
		const int32 PH = static_cast<int32>(Root->GetNumberField(TEXT("height")));
		const double PMinX = Root->GetNumberField(TEXT("min_x_cm"));
		const double PMinY = Root->GetNumberField(TEXT("min_y_cm"));
		const double PSizeX = Root->GetNumberField(TEXT("size_x_cm"));
		const double PSizeY = Root->GetNumberField(TEXT("size_y_cm"));

		if (PW != ExpectedW || PH != ExpectedH ||
			!FMath::IsNearlyEqual(PMinX, static_cast<double>(ExpectedMinXCm), 2.0) ||
			!FMath::IsNearlyEqual(PMinY, static_cast<double>(ExpectedMinYCm), 2.0) ||
			!FMath::IsNearlyEqual(PSizeX, static_cast<double>(ExpectedSizeXCm), 2.0) ||
			!FMath::IsNearlyEqual(PSizeY, static_cast<double>(ExpectedSizeYCm), 2.0))
		{
			UE_LOG(LogTemp, Warning, TEXT("USCPuddleField: prior grid mismatch (%dx%d vs expected %dx%d), ignoring prior"), PW, PH, ExpectedW, ExpectedH);
			return false;
		}

		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *PriorBinPath) || Bytes.Num() != ExpectedW * ExpectedH * 4)
		{
			UE_LOG(LogTemp, Warning, TEXT("USCPuddleField: prior bin size mismatch in %s"), *PriorBinPath);
			return false;
		}
		OutPriorRGBA = MoveTemp(Bytes);
		return true;
	}
}

bool UUSCPuddleFieldLibrary::ReloadPuddleField(const FString& District)
{
	const FString RepoRoot = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("..")));
	const FString BuildDir = FPaths::Combine(RepoRoot, TEXT("Data/City/build"), District);
	const FString MetaPath = FPaths::Combine(BuildDir, TEXT("puddle_mask.json"));
	const FString BinPath = FPaths::Combine(BuildDir, TEXT("puddle_mask.bin"));

	FString JsonStr;
	if (!FFileHelper::LoadFileToString(JsonStr, *MetaPath))
	{
		if (LoadPuddleFieldFromTextureFallback(District))
		{
			return true;
		}
		UE_LOG(LogTemp, Warning, TEXT("USCPuddleField: could not read %s or fallback texture"), *MetaPath);
		GPuddleGrid.bLoaded = false;
		return false;
	}

	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		if (LoadPuddleFieldFromTextureFallback(District))
		{
			return true;
		}
		UE_LOG(LogTemp, Warning, TEXT("USCPuddleField: invalid JSON in %s"), *MetaPath);
		GPuddleGrid.bLoaded = false;
		return false;
	}

	const int32 Width = static_cast<int32>(Root->GetNumberField(TEXT("width")));
	const int32 Height = static_cast<int32>(Root->GetNumberField(TEXT("height")));
	const double MinXCm = Root->GetNumberField(TEXT("min_x_cm"));
	const double MinYCm = Root->GetNumberField(TEXT("min_y_cm"));
	const double SizeXCm = Root->GetNumberField(TEXT("size_x_cm"));
	const double SizeYCm = Root->GetNumberField(TEXT("size_y_cm"));

	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *BinPath) || Bytes.Num() != Width * Height * 4)
	{
		if (LoadPuddleFieldFromTextureFallback(District))
		{
			return true;
		}
		UE_LOG(LogTemp, Warning, TEXT("USCPuddleField: binary mismatch in %s (got %d bytes, expected %d)"),
			*BinPath, Bytes.Num(), Width * Height * 4);
		GPuddleGrid.bLoaded = false;
		return false;
	}

	GPuddleGrid.District = District;
	GPuddleGrid.Width = Width;
	GPuddleGrid.Height = Height;
	GPuddleGrid.MinXCm = MinXCm;
	GPuddleGrid.MinYCm = MinYCm;
	GPuddleGrid.SizeXCm = SizeXCm;
	GPuddleGrid.SizeYCm = SizeYCm;
	GPuddleGrid.RGBA = MoveTemp(Bytes);
	GPuddleGrid.bLoaded = true;

	const bool bLoadedCeil = LoadRainCeilingGridFromDisk(District);
	UE_LOG(LogTemp, Log, TEXT("USCPuddleField: loaded %dx%d grid for '%s' bounds=(%.1f, %.1f) size=(%.1f, %.1f) cm (rain_ceiling_v2=%d)"),
		Width, Height, *District, MinXCm, MinYCm, SizeXCm, SizeYCm, bLoadedCeil ? 1 : 0);
	return true;
}

bool UUSCPuddleFieldLibrary::BakePuddleAndShelterMask(
	UObject* WorldContextObject,
	const FString& District,
	float MinXCm,
	float MinYCm,
	float SizeXCm,
	float SizeYCm,
	int32 Resolution)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World || Resolution <= 16 || SizeXCm <= 100.0f || SizeYCm <= 100.0f)
	{
		return false;
	}

	const int32 W = Resolution;
	const int32 H = Resolution;
	const int32 NumPx = W * H;

	const FString RepoRoot = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("..")));
	const FString BuildDir = FPaths::Combine(RepoRoot, TEXT("Data/City/build"), District);

	TArray<uint8> PriorRGBA;
	const bool bHasPrior = TryLoadHydroPrior(BuildDir, W, H, MinXCm, MinYCm, SizeXCm, SizeYCm, PriorRGBA);

	AActor* BlkActor = nullptr;
	TArray<const AActor*> IgnoreOverhead;
	TArray<const AActor*> IgnoreGround;
	const FString TargetBlkToken = FString::Printf(TEXT("blk_%s"), *District.ToLower());

	static const TCHAR* OverheadIgnoreTokens[] = {
		TEXT("tree"), TEXT("veg_"), TEXT("foliage"), TEXT("pve"), TEXT("shrub"), TEXT("flower"),
		TEXT("lamp"), TEXT("light"), TEXT("signal"), TEXT("bollard"), TEXT("rail"),
		TEXT("sign"), TEXT("scooter"), TEXT("bike"), TEXT("bin"), TEXT("bench"), TEXT("splash"),
		TEXT("fountain"), TEXT("weather_rain"), TEXT("weather_eaves"), TEXT("rain_streak"), TEXT("eaves_drip")
	};

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
#if WITH_EDITOR
		const FString Label = Actor->GetActorLabel().ToLower();
#else
		const FString Label = Actor->GetName().ToLower();
#endif
		if (Label.Contains(TargetBlkToken) || Label.Contains(TEXT("blockout_")))
		{
			BlkActor = Actor;
		}
		bool bIgnoreUp = false;
		for (const TCHAR* Tok : OverheadIgnoreTokens)
		{
			if (Label.Contains(Tok))
			{
				bIgnoreUp = true;
				break;
			}
		}
		if (bIgnoreUp)
		{
			IgnoreOverhead.Add(Actor);
		}
	}

	if (!bHasPrior)
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* Actor = *It;
			if (Actor && BlkActor && Actor != BlkActor)
			{
				IgnoreGround.Add(Actor);
			}
		}
	}

	FCollisionQueryParams GroundParams(SCENE_QUERY_STAT(USCPuddleGround), true);
	GroundParams.AddIgnoredActors(IgnoreGround);

	FCollisionQueryParams OverheadParams(SCENE_QUERY_STAT(USCPuddleShelter), true);
	OverheadParams.AddIgnoredActors(IgnoreOverhead);

	// 5-ray height-aware slanted rain cone:
	//   Ray 0 (w=0.32): straight up (0 deg)
	//   Ray 1 (w=0.24): prevailing rainy wind slant (~20 deg from vertical, tan(20)=0.364)
	//   Ray 2..4 (w=0.1467 each): 3 cross-wind spread rays (~14.5 deg from vertical, tan(14.5)=0.258)
	// Higher shelters (4.8 m footbridge) naturally admit 1.5-2.2 m slanted rain infiltration, while
	// lower shelters (2.5 m bus stop) admit 0.7-1.0 m — zero laser-straight hard dry bars!
	struct FRainRay
	{
		FVector DeltaCm;
		float Weight;
	};
	constexpr float TraceHeightCm = 4400.0f;
	const FRainRay RainRays[5] = {
		{ FVector(0.0, 0.0, TraceHeightCm), 0.32f },
		{ FVector(TraceHeightCm * 0.28, -TraceHeightCm * 0.23, TraceHeightCm), 0.24f },      // Prevailing ~20 deg wind
		{ FVector(-TraceHeightCm * 0.22, TraceHeightCm * 0.14, TraceHeightCm), 0.1467f },    // Opposite ~14.5 deg
		{ FVector(TraceHeightCm * 0.15, TraceHeightCm * 0.21, TraceHeightCm), 0.1467f },     // Cross + ~14.5 deg
		{ FVector(-TraceHeightCm * 0.15, -TraceHeightCm * 0.21, TraceHeightCm), 0.1466f },   // Cross - ~14.5 deg
	};

	TArray<float> GroundZ;
	TArray<float> DirectRainRaw;
	if (!bHasPrior)
	{
		GroundZ.SetNumZeroed(NumPx);
	}
	DirectRainRaw.SetNumZeroed(NumPx);

	const double Dx = static_cast<double>(SizeXCm) / W;
	const double Dy = static_cast<double>(SizeYCm) / H;
	const double StartTime = FPlatformTime::Seconds();

	for (int32 Iy = 0; Iy < H; ++Iy)
	{
		const double Wy = MinYCm + (Iy + 0.5) * Dy;
		const int32 Row = Iy * W;
		for (int32 Ix = 0; Ix < W; ++Ix)
		{
			const double Wx = MinXCm + (Ix + 0.5) * Dx;
			const int32 Idx = Row + Ix;

			float TraceStartZ = 155.0f;
			uint8 SurfU8 = 85;
			if (bHasPrior)
			{
				SurfU8 = PriorRGBA[Idx * 4 + 3];
				TraceStartZ = (SurfU8 >= 128) ? 145.0f : 160.0f;
			}
			else
			{
				FHitResult HitG;
				float Gz = 0.0f;
				if (World->LineTraceSingleByChannel(HitG, FVector(Wx, Wy, 120.0), FVector(Wx, Wy, -80.0), ECC_Visibility, GroundParams))
				{
					Gz = static_cast<float>(HitG.ImpactPoint.Z);
				}
				GroundZ[Idx] = Gz;
				TraceStartZ = Gz + 160.0f;
			}

			// Fast path: trace vertical ray first; if open AND neighbors likely open we still check wind cone
			// for realistic canopy/bridge shadows near all 3D edges!
			const FVector StartPt(Wx, Wy, TraceStartZ);
			float OpenSum = 0.0f;
			for (int32 R = 0; R < 5; ++R)
			{
				FHitResult HitUp;
				const bool bBlocked = World->LineTraceSingleByChannel(
					HitUp, StartPt, StartPt + RainRays[R].DeltaCm, ECC_Visibility, OverheadParams);
				if (!bBlocked)
				{
					OpenSum += RainRays[R].Weight;
				}
			}
			DirectRainRaw[Idx] = OpenSum;
		}
	}

	// Soft 1-pixel feather on 5-ray slanted DirectRain
	TArray<float> ExpTmp;
	TArray<float> DirectRain;
	ExpTmp.SetNumZeroed(NumPx);
	DirectRain.SetNumZeroed(NumPx);
	for (int32 Iy = 0; Iy < H; ++Iy)
	{
		const int32 Row = Iy * W;
		for (int32 Ix = 0; Ix < W; ++Ix)
		{
			const int32 Xm = FMath::Max(0, Ix - 1);
			const int32 Xp = FMath::Min(W - 1, Ix + 1);
			ExpTmp[Row + Ix] = 0.22f * DirectRainRaw[Row + Xm] + 0.56f * DirectRainRaw[Row + Ix] + 0.22f * DirectRainRaw[Row + Xp];
		}
	}
	for (int32 Iy = 0; Iy < H; ++Iy)
	{
		const int32 Ym = FMath::Max(0, Iy - 1) * W;
		const int32 Y0 = Iy * W;
		const int32 Yp = FMath::Min(H - 1, Iy + 1) * W;
		for (int32 Ix = 0; Ix < W; ++Ix)
		{
			DirectRain[Y0 + Ix] = 0.22f * ExpTmp[Ym + Ix] + 0.56f * ExpTmp[Y0 + Ix] + 0.22f * ExpTmp[Yp + Ix];
		}
	}

	// Compute decoupled SurfaceWetFactor (B channel):
	//  - On roads (A>=128): wet traffic tires carry moisture ~4.6 m underneath footbridges (weighted by Prior.B TrafficCarryWeight!)
	//  - On sidewalks/plazas (A<128): wind mist & pedestrian footsteps carry moisture ~1.6 m under canopies & bus shelters,
	//    with a realistic rainy-day ambient humid stone floor of 0.26 deep indoors/under deep overhangs!
	TArray<float> RoadMaskArr;
	TArray<float> SwMaskArr;
	RoadMaskArr.SetNumZeroed(NumPx);
	SwMaskArr.SetNumZeroed(NumPx);
	for (int32 i = 0; i < NumPx; ++i)
	{
		const uint8 Surf = bHasPrior ? PriorRGBA[i * 4 + 3] : ((GroundZ[i] < -2.5f) ? 255 : 85);
		if (Surf >= 128) { RoadMaskArr[i] = 1.0f; }
		else if (Surf >= 40) { SwMaskArr[i] = 1.0f; }
	}

	// PUD-03 v3: Two-pass masked Gaussian-tent diffusion for realistic shelter carry-over & basin connectivity:
	//  - Roads: 7.5 m radius (narrow 4.6 m footbridges stay richly wet 0.80..0.94; >12 m wide viaduct centers dry cleanly)
	//  - Sidewalks / bus shelters / canopies: 2.2 m radius (front eaves splash wet, deep back benches & >5 m arcades dry cleanly)
	const int32 RoadCarryRadiusPx = FMath::Clamp(FMath::RoundToInt(750.0 / FMath::Max(Dx, 1.0)), 6, 32);
	const int32 SwCarryRadiusPx = FMath::Clamp(FMath::RoundToInt(220.0 / FMath::Max(Dx, 1.0)), 3, 16);
	TArray<float> RoadDiffPass1;
	TArray<float> RoadDiffused;
	TArray<float> SwDiffPass1;
	TArray<float> SwDiffused;
	MaskedBoxBlur2D(DirectRain, RoadMaskArr, W, H, RoadCarryRadiusPx, RoadDiffPass1);
	MaskedBoxBlur2D(RoadDiffPass1, RoadMaskArr, W, H, FMath::Max(2, RoadCarryRadiusPx / 2), RoadDiffused);
	MaskedBoxBlur2D(DirectRain, SwMaskArr, W, H, SwCarryRadiusPx, SwDiffPass1);
	MaskedBoxBlur2D(SwDiffPass1, SwMaskArr, W, H, FMath::Max(1, SwCarryRadiusPx / 2), SwDiffused);

	TArray<uint8> RGBA;
	RGBA.SetNumUninitialized(NumPx * 4);
	int32 CarriagewayPx = 0;
	int32 CyclePx = 0;
	int32 SidewalkPx = 0;
	int32 PuddleStandingPx = 0;
	int32 ShelteredPx = 0;
	int32 SemiShelteredPx = 0;

	constexpr float Inv255 = 1.0f / 255.0f;

	for (int32 Iy = 0; Iy < H; ++Iy)
	{
		const double Wy = MinYCm + (Iy + 0.5) * Dy;
		const float Ym = static_cast<float>(-Wy / 100.0);
		const int32 Row = Iy * W;
		for (int32 Ix = 0; Ix < W; ++Ix)
		{
			const double Wx = MinXCm + (Ix + 0.5) * Dx;
			const float Xm = static_cast<float>(Wx / 100.0);
			const int32 Idx = Row + Ix;
			const int32 Off = Idx * 4;

			const float DRain = FMath::Clamp(DirectRain[Idx], 0.0f, 1.0f);
			if (DRain < 0.20f) { ++ShelteredPx; }
			else if (DRain < 0.85f) { ++SemiShelteredPx; }

			float Hydro = 0.0f;
			float CarryWeight = 0.30f;
			uint8 SurfU8 = 0;

			if (bHasPrior)
			{
				Hydro = PriorRGBA[Off + 0] * Inv255;
				CarryWeight = PriorRGBA[Off + 2] * Inv255;
				SurfU8 = PriorRGBA[Off + 3];

				// Subtle eave drip-line pool gain right outside shelter boundaries (DRain in 0.38..0.86)
				if (SurfU8 > 0 && DRain > 0.35f && DRain < 0.90f)
				{
					const float Drip = SmoothStep01(0.35f, 0.62f, DRain) * (1.0f - SmoothStep01(0.72f, 0.92f, DRain));
					Hydro = FMath::Clamp(Hydro + 0.10f * Drip, 0.0f, 0.88f);
				}

				if (SurfU8 >= 220) { ++CarriagewayPx; }
				else if (SurfU8 >= 128) { ++CyclePx; }
				else if (SurfU8 >= 40) { ++SidewalkPx; }
			}
			else
			{
				const float Gz = GroundZ[Idx];
				const bool bIsRoad = (Gz < -2.5f);
				const float NMacro = SmoothNoise2D(Xm, Ym, 0.14f);
				const float NDetail = SmoothNoise2D(Xm + 37.0f, Ym - 19.0f, 0.55f);
				const float Organic = 0.65f * NMacro + 0.35f * NDetail;
				if (bIsRoad)
				{
					++CarriagewayPx;
					SurfU8 = 255;
					CarryWeight = 0.72f;
					const float AboveGutterCm = FMath::Max(0.0f, Gz + 15.0f);
					const float Gutter = 1.0f - SmoothStep01(1.2f, 4.0f, AboveGutterCm);
					Hydro = FMath::Clamp(FMath::Max(Gutter * 0.75f, SmoothStep01(0.54f, 0.82f, Organic) * 0.58f), 0.0f, 0.85f);
				}
				else
				{
					++SidewalkPx;
					SurfU8 = 85;
					CarryWeight = 0.28f;
					Hydro = SmoothStep01(0.48f, 0.78f, Organic) * 0.58f;
				}
			}

			// Compute physically continuous ShelterCarryReach (B channel) decoupled from DirectRain (G channel)!
			float SurfaceWet = DRain;
			if (SurfU8 >= 128)
			{
				// Road under footbridge: tire spray + kerb runoff keep narrow 4.6 m bridges richly dark wet (0.80..0.94),
				// while truly wide (>12 m) viaducts / tunnels decay cleanly toward dry core (0.24)!
				const float Carried = 0.24f + RoadDiffused[Idx] * (0.56f + 0.20f * CarryWeight);
				SurfaceWet = FMath::Clamp(FMath::Max(DRain, Carried), 0.24f, 1.0f);
			}
			else if (SurfU8 >= 40)
			{
				// Sidewalk / bus shelter / canopy: eaves splash + footstep carry (2.2 m), deep recess drops cleanly to ~0.20!
				const float Carried = 0.20f + SwDiffused[Idx] * 0.64f;
				SurfaceWet = FMath::Clamp(FMath::Max(DRain, Carried), 0.20f, 1.0f);
			}
			else
			{
				SurfaceWet = FMath::Clamp(FMath::Max(DRain, 0.20f), 0.20f, 1.0f);
			}

			// Shared hydrostatic telemetry check
			const float PuddleSupply = (SurfU8 >= 128)
				? FMath::Lerp(0.86f, 1.0f, DRain) * FMath::Lerp(0.22f, 1.0f, FMath::Clamp((SurfaceWet - 0.20f) / 0.52f, 0.0f, 1.0f))
				: FMath::Lerp(0.46f, 1.0f, DRain) * FMath::Lerp(0.15f, 1.0f, FMath::Clamp((SurfaceWet - 0.16f) / 0.50f, 0.0f, 1.0f));
			const float MicroH = EvaluateMicroHeight(static_cast<float>(Wx), static_cast<float>(Wy), SurfU8 * Inv255);
			if (Hydro * PuddleSupply - MicroH > 0.05f)
			{
				++PuddleStandingPx;
			}

			RGBA[Off + 0] = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(Hydro * 255.0f), 0, 255));
			RGBA[Off + 1] = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(DRain * 255.0f), 0, 255));
			RGBA[Off + 2] = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(SurfaceWet * 255.0f), 0, 255));
			RGBA[Off + 3] = SurfU8;
		}
	}

	IFileManager::Get().MakeDirectory(*BuildDir, true);
	const FString BinPath = FPaths::Combine(BuildDir, TEXT("puddle_mask.bin"));
	const FString MetaPath = FPaths::Combine(BuildDir, TEXT("puddle_mask.json"));

	if (!FFileHelper::SaveArrayToFile(RGBA, *BinPath))
	{
		UE_LOG(LogTemp, Error, TEXT("USCPuddleField: failed to save %s"), *BinPath);
		return false;
	}

	const FString MetaJson = FString::Printf(
		TEXT("{\n  \"district\": \"%s\",\n  \"schema\": \"pud01_v2_slanted\",\n  \"used_hydro_prior\": %s,\n  \"width\": %d,\n  \"height\": %d,\n  \"min_x_cm\": %.1f,\n  \"min_y_cm\": %.1f,\n  \"size_x_cm\": %.1f,\n  \"size_y_cm\": %.1f,\n  \"texel_cm\": %.2f,\n  \"stats\": {\n    \"carriageway_px\": %d,\n    \"cycle_px\": %d,\n    \"sidewalk_px\": %d,\n    \"standing_puddle_px\": %d,\n    \"sheltered_px\": %d,\n    \"semi_sheltered_px\": %d\n  }\n}\n"),
		*District, bHasPrior ? TEXT("true") : TEXT("false"),
		W, H, MinXCm, MinYCm, SizeXCm, SizeYCm, Dx,
		CarriagewayPx, CyclePx, SidewalkPx, PuddleStandingPx, ShelteredPx, SemiShelteredPx);
	FFileHelper::SaveStringToFile(MetaJson, *MetaPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);

	GPuddleGrid.District = District;
	GPuddleGrid.Width = W;
	GPuddleGrid.Height = H;
	GPuddleGrid.MinXCm = MinXCm;
	GPuddleGrid.MinYCm = MinYCm;
	GPuddleGrid.SizeXCm = SizeXCm;
	GPuddleGrid.SizeYCm = SizeYCm;
	GPuddleGrid.RGBA = MoveTemp(RGBA);
	GPuddleGrid.bLoaded = true;

	const double Elapsed = FPlatformTime::Seconds() - StartTime;
	UE_LOG(LogTemp, Log, TEXT("USCPuddleField: baked %dx%d PUD-01 v2 mask (prior=%d, %.1f cm/texel) in %.2fs | cw=%d cyc=%d sw=%d puddle=%d sheltered=%d semi=%d"),
		W, H, bHasPrior ? 1 : 0, Dx, Elapsed, CarriagewayPx, CyclePx, SidewalkPx, PuddleStandingPx, ShelteredPx, SemiShelteredPx);
	return true;
}

bool UUSCPuddleFieldLibrary::IsPuddleFieldLoaded()
{
	return GPuddleGrid.bLoaded;
}

float UUSCPuddleFieldLibrary::EvaluateNoisePuddle(float WorldXCm, float WorldYCm)
{
	const float Px = WorldXCm / 100.0f;
	const float Py = WorldYCm / 100.0f;
	float Total = 0.0f;
	float Amplitude = 0.65f;
	float Frequency = 0.35f;
	for (int32 Octave = 0; Octave < 2; ++Octave)
	{
		const float Qx = Px * Frequency;
		const float Qy = Py * Frequency;
		const float Ix = FMath::FloorToFloat(Qx);
		const float Iy = FMath::FloorToFloat(Qy);
		float Fx = Qx - Ix;
		float Fy = Qy - Iy;
		Fx = Fx * Fx * (3.0f - 2.0f * Fx);
		Fy = Fy * Fy * (3.0f - 2.0f * Fy);
		const float A = NoiseHash2D(Ix, Iy);
		const float B = NoiseHash2D(Ix + 1.0f, Iy);
		const float C = NoiseHash2D(Ix, Iy + 1.0f);
		const float D = NoiseHash2D(Ix + 1.0f, Iy + 1.0f);
		Total += Amplitude * FMath::Lerp(FMath::Lerp(A, B, Fx), FMath::Lerp(C, D, Fx), Fy);
		Amplitude *= 0.5f;
		Frequency *= 3.1f;
	}
	return SmoothStep01(0.52f, 0.68f, Total);
}

float UUSCPuddleFieldLibrary::EvaluateMicroHeight(float WorldXCm, float WorldYCm, float SurfaceClass)
{
	const float Px = WorldXCm / 100.0f;
	const float Py = WorldYCm / 100.0f;

	if (SurfaceClass > 0.20f && SurfaceClass < 0.50f)
	{
		const float Qy = Py / 0.3f;
		const float Qx = Px / 0.6f + 0.5f * FMath::FloorToFloat(Qy);
		const float Cx = FMath::FloorToFloat(Qx);
		const float Cy = FMath::FloorToFloat(Qy);
		const float Fx = Qx - Cx;
		const float Fy = Qy - Cy;
		const float Joint = FMath::Min(FMath::Min(Fx, 1.0f - Fx) * 0.6f, FMath::Min(Fy, 1.0f - Fy) * 0.3f);
		const float Grout = 1.0f - SmoothStep01(0.005f, 0.018f, Joint);
		const float SlabH = 0.27f + 0.18f * (NoiseHash2D(Cx, Cy) - 0.5f);
		const float MicroTex = 0.045f * SmoothNoise2D(Px + 7.1f, Py - 3.9f, 1.80f);
		return FMath::Clamp(SlabH + MicroTex - 0.15f * Grout, 0.07f, 0.48f);
	}

	const float N1 = SmoothNoise2D(Px, Py, 0.85f);
	const float N2 = SmoothNoise2D(Px + 19.3f, Py - 11.7f, 2.40f);
	return 0.24f + 0.14f * N1 + 0.07f * N2;
}

FUSCPuddleSample UUSCPuddleFieldLibrary::SamplePuddleAtWorldXY(float WorldXCm, float WorldYCm, bool bUseGeometric, float Wetness)
{
	FUSCPuddleSample Out;
	const float W = FMath::Clamp(Wetness, 0.0f, 1.0f);
	if (!bUseGeometric)
	{
		Out.RawPuddle = EvaluateNoisePuddle(WorldXCm, WorldYCm);
		Out.RainExposure = 1.0f;
		Out.KerbGutter = 1.0f;
		Out.RoadMask = 1.0f;
		Out.SurfaceClass = 1.0f;
		Out.MicroHeight = 0.34f;
		Out.WaterDepth = Out.RawPuddle * W;
		Out.CapillaryHalo = Out.WaterDepth;
		return Out;
	}

	if (!GPuddleGrid.bLoaded)
	{
		ReloadPuddleField(TEXT("equad"));
	}
	const FLinearColor S = GPuddleGrid.SampleBilinear(WorldXCm, WorldYCm);
	const float Hydro = FMath::Clamp(S.R, 0.0f, 1.0f);
	const float StaticDirectRain = FMath::Clamp(S.G, 0.0f, 1.0f);
	const float StaticSurfaceWet = FMath::Clamp(S.B, 0.0f, 1.0f);
	const float SurfClass = FMath::Clamp(S.A, 0.0f, 1.0f);

	const float MicroH = EvaluateMicroHeight(WorldXCm, WorldYCm, SurfClass);

	// PUD-03 v3: 3-Field Physically-Grounded Shelter Hydrology coupled 1:1 with M_BlkSurface!
	float DirectRain = StaticDirectRain;
	float FineMist = StaticSurfaceWet;
	if (GRainCeilingGrid.bLoaded)
	{
		const FLinearColor C0 = GRainCeilingGrid.SampleNearest(WorldXCm, WorldYCm);
		const float GzCm = C0.B * 800.0f - 200.0f;
		EvaluateDynamicWindFields(WorldXCm, WorldYCm, GzCm, GRuntimeWetnessWindXMps, GRuntimeWetnessWindYMps, DirectRain, FineMist);
	}

	float SurfaceWet = StaticSurfaceWet;
	float PuddleSupply = 1.0f;
	if (SurfClass >= 0.50f)
	{
		const float DeepShelterReach = FMath::Clamp((StaticSurfaceWet - 0.20f) / 0.52f, 0.0f, 1.0f);
		const float MicroBias = (0.34f - MicroH) * 0.32f * (1.0f - DirectRain);
		const float RoadCarry = FMath::Clamp(StaticSurfaceWet * 0.94f + 0.06f * FineMist, 0.0f, 1.0f);
		const float RoadWetBase = FMath::Lerp(RoadCarry * 0.90f, 1.00f, FMath::Clamp(0.55f * FineMist + 0.45f * DirectRain, 0.0f, 1.0f));
		SurfaceWet = FMath::Clamp(FMath::Max(RoadWetBase, 0.78f * DeepShelterReach) + MicroBias, 0.0f, 1.0f);
		const float RoadRunoff = FMath::Lerp(0.86f, 1.00f, FMath::Clamp(0.60f * FineMist + 0.40f * DirectRain, 0.0f, 1.0f));
		PuddleSupply = RoadRunoff * FMath::Lerp(0.22f, 1.00f, DeepShelterReach);
	}
	else
	{
		const float DeepShelterReach = FMath::Clamp((StaticSurfaceWet - 0.16f) / 0.50f, 0.0f, 1.0f);
		const float MicroBias = (0.32f - MicroH) * 0.65f * (1.0f - DirectRain);
		const float SwCarry = StaticSurfaceWet * 0.76f;
		const float SwWetBase = FMath::Max(FMath::Clamp(0.62f * FineMist + 0.38f * DirectRain, 0.0f, 1.0f), SwCarry);
		SurfaceWet = FMath::Clamp(SwWetBase + MicroBias, 0.0f, 1.0f);
		const float SwRunoff = FMath::Lerp(0.46f, 1.00f, FMath::Clamp(0.65f * FineMist + 0.35f * DirectRain, 0.0f, 1.0f));
		PuddleSupply = SwRunoff * FMath::Lerp(0.15f, 1.00f, DeepShelterReach);
	}

	const float WaterLevel = Hydro * PuddleSupply * W;
	const float DepthRaw = WaterLevel - MicroH;

	Out.RawPuddle = Hydro;
	Out.RainExposure = DirectRain;
	Out.KerbGutter = SurfaceWet;
	Out.SurfaceClass = SurfClass;
	Out.RoadMask = (SurfClass >= 0.50f) ? 1.0f : 0.0f;
	Out.MicroHeight = MicroH;
	Out.CapillaryHalo = SmoothStep01(-0.14f, 0.03f, DepthRaw) * W * SurfaceWet;
	Out.WaterDepth = FMath::Clamp(DepthRaw / 0.40f, 0.0f, 1.0f);
	return Out;
}

FVector4 UUSCPuddleFieldLibrary::GetPuddleBoundsCm()
{
	return FVector4(
		static_cast<float>(GPuddleGrid.MinXCm),
		static_cast<float>(GPuddleGrid.MinYCm),
		static_cast<float>(GPuddleGrid.SizeXCm),
		static_cast<float>(GPuddleGrid.SizeYCm));
}

bool UUSCPuddleFieldLibrary::BakeRainCeilingAndEavesDrips(
	UObject* WorldContextObject,
	const FString& District,
	float MinXCm,
	float MinYCm,
	float SizeXCm,
	float SizeYCm,
	int32 Resolution)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World || Resolution <= 16 || SizeXCm <= 100.0f || SizeYCm <= 100.0f)
	{
		return false;
	}

	if (!GPuddleGrid.bLoaded || GPuddleGrid.District != District)
	{
		ReloadPuddleField(District);
	}

	const int32 W = Resolution;
	const int32 H = Resolution;
	const int32 NumPx = W * H;

	static const TCHAR* OverheadIgnoreTokens[] = {
		TEXT("tree"), TEXT("veg_"), TEXT("foliage"), TEXT("pve"), TEXT("shrub"), TEXT("flower"),
		TEXT("lamp"), TEXT("light"), TEXT("signal"), TEXT("bollard"), TEXT("rail"),
		TEXT("sign"), TEXT("scooter"), TEXT("bike"), TEXT("bin"), TEXT("bench"), TEXT("splash"),
		TEXT("fountain"), TEXT("weather_rain"), TEXT("weather_eaves"), TEXT("rain_streak"), TEXT("eaves_drip")
	};

	TArray<const AActor*> IgnoreOverhead;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
#if WITH_EDITOR
		const FString Label = Actor->GetActorLabel().ToLower();
#else
		const FString Label = Actor->GetName().ToLower();
#endif
		for (const TCHAR* Tok : OverheadIgnoreTokens)
		{
			if (Label.Contains(Tok))
			{
				IgnoreOverhead.Add(Actor);
				break;
			}
		}
	}

	FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(USCRainCeiling), true);
	QueryParams.AddIgnoredActors(IgnoreOverhead);

	TArray<float> CeilingZ;
	TArray<float> RoofTopZ;
	TArray<float> GroundZ;
	TArray<uint8> HasRoof;
	TArray<uint8> SurfClass;
	// Open sky uses sentinel -200 cm (0 byte) so even bilinear filtering could never synthesize phantom sky walls
	CeilingZ.Init(-200.0f, NumPx);
	RoofTopZ.Init(-200.0f, NumPx);
	GroundZ.SetNumZeroed(NumPx);
	HasRoof.SetNumZeroed(NumPx);
	SurfClass.SetNumZeroed(NumPx);

	const double Dx = static_cast<double>(SizeXCm) / W;
	const double Dy = static_cast<double>(SizeYCm) / H;
	const double StartTime = FPlatformTime::Seconds();

	int32 RoofPxCount = 0;
	int32 LowShelterPxCount = 0;

	for (int32 Iy = 0; Iy < H; ++Iy)
	{
		const double Wy = MinYCm + (Iy + 0.5) * Dy;
		const int32 Row = Iy * W;
		for (int32 Ix = 0; Ix < W; ++Ix)
		{
			const double Wx = MinXCm + (Ix + 0.5) * Dx;
			const int32 Idx = Row + Ix;

			const FLinearColor PS = GPuddleGrid.SampleBilinear(Wx, Wy);
			const uint8 SurfU8 = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(PS.A * 255.0f), 0, 255));
			SurfClass[Idx] = SurfU8;

			// 1. Exact walkable ground height (roads -15 cm, cycle -12 cm, plaza 0 cm, steps/ramps)
			float Gz = (SurfU8 >= 220) ? -15.0f : ((SurfU8 >= 128) ? -12.0f : 0.0f);
			{
				FHitResult HitG;
				if (World->LineTraceSingleByChannel(HitG, FVector(Wx, Wy, 180.0), FVector(Wx, Wy, -120.0), ECC_Visibility, QueryParams))
				{
					Gz = FMath::Clamp(static_cast<float>(HitG.ImpactPoint.Z), -60.0f, 160.0f);
				}
			}
			GroundZ[Idx] = Gz;

			// 2. 3D architectural roof slab: RoofBotZ (underside ceiling) + RoofTopZ (top deck / building roof)
			const float StartZ = Gz + 165.0f;
			FHitResult HitUp;
			bool bRoof = false;
			float BotZ = -200.0f;
			float TopZ = -200.0f;
			if (SurfU8 < 40)
			{
				// Solid building footprint: blocks slanted wind-driven rain continuously from ground to roof!
				FHitResult HitDown;
				if (World->LineTraceSingleByChannel(HitDown, FVector(Wx, Wy, 18000.0), FVector(Wx, Wy, StartZ), ECC_Visibility, QueryParams))
				{
					bRoof = true;
					BotZ = Gz;
					TopZ = FMath::Clamp(static_cast<float>(HitDown.ImpactPoint.Z), Gz + 250.0f, 3800.0f);
				}
			}
			else if (World->LineTraceSingleByChannel(HitUp, FVector(Wx, Wy, StartZ), FVector(Wx, Wy, Gz + 3200.0), ECC_Visibility, QueryParams))
			{
				bRoof = true;
				BotZ = static_cast<float>(HitUp.ImpactPoint.Z);
				// Trace downward from sky to get exact upper deck / roof top height (e.g. Baida bridge top ~6.5 m, bus shelter ~2.7 m)
				FHitResult HitTop;
				if (World->LineTraceSingleByChannel(HitTop, FVector(Wx, Wy, 18000.0), FVector(Wx, Wy, BotZ - 10.0), ECC_Visibility, QueryParams))
				{
					TopZ = FMath::Clamp(static_cast<float>(HitTop.ImpactPoint.Z), BotZ + 22.0f, 3800.0f);
				}
				else
				{
					TopZ = FMath::Clamp(BotZ + 80.0f, BotZ + 22.0f, 3800.0f);
				}
			}

			if (bRoof)
			{
				HasRoof[Idx] = 1;
				CeilingZ[Idx] = BotZ;
				RoofTopZ[Idx] = TopZ;
				++RoofPxCount;
				if (BotZ >= Gz + 210.0f && BotZ <= Gz + 1200.0f)
				{
					++LowShelterPxCount;
				}
			}
		}
	}

	// 3. Encode rain_ceiling.bin (RGBA8, PUD-03 v2 3D slab schema):
	//    R = RoofBotZ_cm in [-200, +2600] cm (2800 cm span, ~11 cm precision)
	//    G = RoofTopZ_cm in [-200, +3800] cm (4000 cm span, ~15.7 cm precision)
	//    B = GroundZ_cm  in [-200, +600]  cm (800 cm span, ~3.1 cm precision)
	//    A = 255 if overhead shelter/building present, 0 if open sky
	TArray<uint8> RGBA;
	RGBA.SetNumUninitialized(NumPx * 4);
	for (int32 i = 0; i < NumPx; ++i)
	{
		const float BotNorm = FMath::Clamp((CeilingZ[i] + 200.0f) / 2800.0f, 0.0f, 1.0f);
		const float TopNorm = FMath::Clamp((RoofTopZ[i] + 200.0f) / 4000.0f, 0.0f, 1.0f);
		const float GNorm   = FMath::Clamp((GroundZ[i]  + 200.0f) / 800.0f,  0.0f, 1.0f);
		const int32 Off = i * 4;
		RGBA[Off + 0] = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(BotNorm * 255.0f), 0, 255));
		RGBA[Off + 1] = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(TopNorm * 255.0f), 0, 255));
		RGBA[Off + 2] = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(GNorm   * 255.0f), 0, 255));
		RGBA[Off + 3] = HasRoof[i] ? 255 : 0;
	}

	// 4. Automatically extract geometrically pinned, sparse architectural eaves-drip anchors (2.15 m .. 11.8 m)
	//    via 2-step millimeter 3D ray-snap (inward fascia hit + upward soffit lock) -> ZERO floating mid-air origins!
	struct FEaveAnchor
	{
		double Xm;
		double Ym;
		float TopZm;
		float BotZm;
		float Nx;
		float Ny;
	};
	TArray<FEaveAnchor> Anchors;
	TSet<FIntPoint> UsedCells;
	int32 BandBus = 0;
	int32 BandCanopyBridge = 0;
	int32 BandHighEave = 0;

	const int32 Offs[4][2] = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } };

	for (int32 Iy = 1; Iy < H - 1; ++Iy)
	{
		const double Wy = MinYCm + (Iy + 0.5) * Dy;
		const int32 Row = Iy * W;
		for (int32 Ix = 1; Ix < W - 1; ++Ix)
		{
			const int32 Idx = Row + Ix;
			if (!HasRoof[Idx])
			{
				continue;
			}
			const float Gz = GroundZ[Idx];
			const float Cz = CeilingZ[Idx];
			const float RelH = Cz - Gz;
			// Only architectural canopies, bus shelters, footbridges, and low/mid commercial eaves (2.15 m .. 11.8 m)
			if (RelH < 215.0f || RelH > 1180.0f)
			{
				continue;
			}

			double SumNx = 0.0;
			double SumNy = 0.0;
			float OpenGzSum = 0.0f;
			int32 OpenWalkableCount = 0;
			for (int32 K = 0; K < 4; ++K)
			{
				const int32 NIdx = (Iy + Offs[K][1]) * W + (Ix + Offs[K][0]);
				if (!HasRoof[NIdx] && SurfClass[NIdx] >= 40)
				{
					SumNx += Offs[K][0];
					SumNy += Offs[K][1];
					OpenGzSum += GroundZ[NIdx];
					++OpenWalkableCount;
				}
			}
			if (OpenWalkableCount == 0)
			{
				continue;
			}

			const double Len = FMath::Sqrt(SumNx * SumNx + SumNy * SumNy);
			const double Nx = (Len > 1e-4) ? (SumNx / Len) : 1.0;
			const double Ny = (Len > 1e-4) ? (SumNy / Len) : 0.0;
			const double Wx = MinXCm + (Ix + 0.5) * Dx;
			const float OpenGz = OpenGzSum / static_cast<float>(OpenWalkableCount);

			// Step 1: Horizontal inward 3D ray-snap from open air to exact concrete/metal fascia face
			const float SlabThick = FMath::Clamp(RoofTopZ[Idx] - Cz, 18.0f, 120.0f);
			const float EdgeProbeZ = Cz + FMath::Clamp(SlabThick * 0.42f, 8.0f, 32.0f);
			const FVector SideStart(Wx + Nx * 115.0, Wy + Ny * 115.0, EdgeProbeZ);
			const FVector SideEnd(Wx - Nx * 75.0, Wy - Ny * 75.0, EdgeProbeZ);
			FHitResult HitSide;
			if (!World->LineTraceSingleByChannel(HitSide, SideStart, SideEnd, ECC_Visibility, QueryParams) || HitSide.bStartPenetrating)
			{
				continue;
			}

			// Use true 3D fascia outward normal (works cleanly on tilted 6-deg bridges & curved canopies!)
			FVector2D Sn(static_cast<float>(HitSide.ImpactNormal.X), static_cast<float>(HitSide.ImpactNormal.Y));
			if (Sn.SizeSquared() > 0.08f)
			{
				Sn.Normalize();
			}
			else
			{
				Sn = FVector2D(static_cast<float>(Nx), static_cast<float>(Ny));
			}

			// Step 2: Step 3.5 cm INWARD underneath real beam/canopy lip and lock TopZ onto solid underside soffit
			const double SnapX = HitSide.ImpactPoint.X - static_cast<double>(Sn.X) * 3.5;
			const double SnapY = HitSide.ImpactPoint.Y - static_cast<double>(Sn.Y) * 3.5;
			FHitResult HitUp;
			if (!World->LineTraceSingleByChannel(
					HitUp,
					FVector(SnapX, SnapY, Cz - 45.0),
					FVector(SnapX, SnapY, EdgeProbeZ + 22.0),
					ECC_Visibility,
					QueryParams)
				|| HitUp.bStartPenetrating)
			{
				continue;
			}

			// Embed 1.5 cm UP into the real concrete/metal soffit so droplets visibly swell and detach right off the lip!
			const float TopZ = static_cast<float>(HitUp.ImpactPoint.Z) + 1.5f;
			float BotZ = OpenGz;
			FHitResult HitBot;
			if (World->LineTraceSingleByChannel(
					HitBot,
					FVector(SnapX, SnapY, HitUp.ImpactPoint.Z - 16.0),
					FVector(SnapX, SnapY, OpenGz - 60.0),
					ECC_Visibility,
					QueryParams)
				&& !HitBot.bStartPenetrating)
			{
				BotZ = static_cast<float>(HitBot.ImpactPoint.Z);
			}
			if (TopZ - BotZ < 175.0f || (TopZ - BotZ) > 1220.0f)
			{
				continue;
			}

			// Step 3: Sparse natural architectural clustering (~2.5-4.0 m spacing -> ~70% fewer drips, zero shower-curtain wall!)
			const double CellThinCm = (RelH < 320.0f) ? 230.0 : 285.0;
			const FIntPoint ThinKey(FMath::FloorToInt(SnapX / CellThinCm), FMath::FloorToInt(SnapY / CellThinCm));
			if (UsedCells.Contains(ThinKey))
			{
				continue;
			}
			UsedCells.Add(ThinKey);

			const float CellHash = NoiseHash2D(static_cast<float>(ThinKey.X) * 1.73f + 13.1f, static_cast<float>(ThinKey.Y) * 2.29f - 7.9f);
			const float ClusterWave = SmoothNoise2D(static_cast<float>(SnapX * 0.01), static_cast<float>(SnapY * 0.01), 0.14f);
			const float KeepProb = (RelH < 320.0f)
				? FMath::Lerp(0.55f, 0.92f, ClusterWave)
				: FMath::Lerp(0.38f, 0.86f, ClusterWave);
			if (CellHash > KeepProb)
			{
				continue;
			}

			FEaveAnchor& A = Anchors.AddDefaulted_GetRef();
			A.Xm = SnapX / 100.0;
			A.Ym = -SnapY / 100.0; // ENU north metres
			A.TopZm = TopZ / 100.0f;
			A.BotZm = BotZ / 100.0f;
			A.Nx = Sn.X;
			A.Ny = -Sn.Y;

			if (RelH < 320.0f) { ++BandBus; }
			else if (RelH < 660.0f) { ++BandCanopyBridge; }
			else { ++BandHighEave; }
		}
	}

	const FString RepoRoot = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("..")));
	const FString BuildDir = FPaths::Combine(RepoRoot, TEXT("Data/City/build"), District);
	IFileManager::Get().MakeDirectory(*BuildDir, true);

	const FString BinPath = FPaths::Combine(BuildDir, TEXT("rain_ceiling.bin"));
	const FString MetaPath = FPaths::Combine(BuildDir, TEXT("rain_ceiling.json"));
	const FString DripsPath = FPaths::Combine(BuildDir, TEXT("eaves_drips.json"));

	if (!FFileHelper::SaveArrayToFile(RGBA, *BinPath))
	{
		UE_LOG(LogTemp, Error, TEXT("USCPuddleField: Failed to write %s"), *BinPath);
		return false;
	}

	const FString MetaJson = FString::Printf(
		TEXT("{\n"
			"  \"district\": \"%s\",\n"
			"  \"schema\": \"pud03_rain_ceiling_v2_slab\",\n"
			"  \"width\": %d,\n"
			"  \"height\": %d,\n"
			"  \"min_x_cm\": %.1f,\n"
			"  \"min_y_cm\": %.1f,\n"
			"  \"size_x_cm\": %.1f,\n"
			"  \"size_y_cm\": %.1f,\n"
			"  \"bot_min_cm\": -200.0,\n"
			"  \"bot_span_cm\": 2800.0,\n"
			"  \"top_min_cm\": -200.0,\n"
			"  \"top_span_cm\": 4000.0,\n"
			"  \"ground_min_cm\": -200.0,\n"
			"  \"ground_span_cm\": 800.0,\n"
			"  \"stats\": {\n"
			"    \"roof_px\": %d,\n"
			"    \"low_shelter_px\": %d,\n"
			"    \"eaves_drip_anchors\": %d,\n"
			"    \"band_bus_shelter_2p1_3p2m\": %d,\n"
			"    \"band_bridge_canopy_3p2_6p6m\": %d,\n"
			"    \"band_high_eave_6p6_11p8m\": %d\n"
			"  }\n"
			"}\n"),
		*District, W, H, MinXCm, MinYCm, SizeXCm, SizeYCm,
		RoofPxCount, LowShelterPxCount, Anchors.Num(), BandBus, BandCanopyBridge, BandHighEave);
	FFileHelper::SaveStringToFile(MetaJson, *MetaPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);

	// Update in-memory rain ceiling grid immediately
	LoadRainCeilingGridFromDisk(District);

	// Write compact JSON array of eaves drip anchors
	FString DripsJson;
	DripsJson.Reserve(Anchors.Num() * 56 + 256);
	DripsJson += FString::Printf(TEXT("{\"district\":\"%s\",\"count\":%d,\"anchors\":[\n"), *District, Anchors.Num());
	for (int32 i = 0; i < Anchors.Num(); ++i)
	{
		const FEaveAnchor& A = Anchors[i];
		DripsJson += FString::Printf(
			TEXT("[%.2f,%.2f,%.2f,%.2f,%.2f,%.2f]%s\n"),
			A.Xm, A.Ym, A.TopZm, A.BotZm, A.Nx, A.Ny,
			(i + 1 < Anchors.Num()) ? TEXT(",") : TEXT(""));
	}
	DripsJson += TEXT("]}\n");
	FFileHelper::SaveStringToFile(DripsJson, *DripsPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);

	const double Elapsed = FPlatformTime::Seconds() - StartTime;
	UE_LOG(LogTemp, Log, TEXT("USCPuddleField: Baked PUD-03 v2 %dx%d rain_ceiling_slab + %d eaves drips (bus=%d bridge/canopy=%d high=%d) in %.2f s"),
		W, H, Anchors.Num(), BandBus, BandCanopyBridge, BandHighEave, Elapsed);
	return true;
}

void UUSCPuddleFieldLibrary::SetRuntimeWetnessWindXY(float WindXMps, float WindYMps)
{
	GRuntimeWetnessWindXMps = FMath::Clamp(WindXMps, -30.0f, 30.0f);
	GRuntimeWetnessWindYMps = FMath::Clamp(WindYMps, -30.0f, 30.0f);
}

FVector2D UUSCPuddleFieldLibrary::GetRuntimeWetnessWindXY()
{
	return FVector2D(GRuntimeWetnessWindXMps, GRuntimeWetnessWindYMps);
}

float UUSCPuddleFieldLibrary::EvaluateDynamicDirectRain(float WorldXCm, float WorldYCm, float WorldZCm, float WindXMps, float WindYMps)
{
	float DirectDrop = 1.0f;
	float FineMist = 1.0f;
	EvaluateDynamicWindFields(WorldXCm, WorldYCm, WorldZCm, WindXMps, WindYMps, DirectDrop, FineMist);
	return DirectDrop;
}

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FUSCPuddleMicroHeightTest, "USC.Puddle.MicroHeightAndFlooding", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FUSCPuddleMicroHeightTest::RunTest(const FString& Parameters)
{
	for (int32 i = 0; i < 20; ++i)
	{
		const float H = UUSCPuddleFieldLibrary::EvaluateMicroHeight(i * 137.0f - 900.0f, i * 89.0f - 400.0f, 1.0f);
		TestTrue(TEXT("Asphalt micro-height in [0.24, 0.45]"), H >= 0.239f && H <= 0.451f);
	}

	const float SlabCenter = UUSCPuddleFieldLibrary::EvaluateMicroHeight(30.0f, 15.0f, 0.333f);
	const float GroutEdge = UUSCPuddleFieldLibrary::EvaluateMicroHeight(0.2f, 15.0f, 0.333f);
	TestTrue(TEXT("Flagstone grout joint is lower than slab center"), GroutEdge < SlabCenter - 0.10f);

	const FUSCPuddleSample Dry = UUSCPuddleFieldLibrary::SamplePuddleAtWorldXY(0.0f, 0.0f, true, 0.0f);
	TestEqual(TEXT("Dry weather water depth is zero"), Dry.WaterDepth, 0.0f);
	TestEqual(TEXT("Dry weather capillary halo is zero"), Dry.CapillaryHalo, 0.0f);

	return true;
}

#endif
