#include "USCGameMode.h"

#include "USCFlyPawn.h"

AUSCGameMode::AUSCGameMode()
{
	DefaultPawnClass = AUSCFlyPawn::StaticClass();
}
