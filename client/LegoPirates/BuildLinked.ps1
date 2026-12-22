# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoPirates/*" -Force -Recurse
dotnet publish "./LegoPirates.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoPirates" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location