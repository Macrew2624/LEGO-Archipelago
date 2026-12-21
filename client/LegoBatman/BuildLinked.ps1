# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoBatman/*" -Force -Recurse
dotnet publish "./LegoBatman.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoBatman" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location