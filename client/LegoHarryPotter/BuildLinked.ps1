# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoHarryPotter/*" -Force -Recurse
dotnet publish "./LegoHarryPotter.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoHarryPotter" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location