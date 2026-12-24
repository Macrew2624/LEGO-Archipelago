# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoBatman2/*" -Force -Recurse
dotnet publish "./LegoBatman2.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoBatman2" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location