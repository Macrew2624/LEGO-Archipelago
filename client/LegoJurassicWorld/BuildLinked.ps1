# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoJurassicWorld/*" -Force -Recurse
dotnet publish "./LegoJurassicWorld.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoJurassicWorld" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location