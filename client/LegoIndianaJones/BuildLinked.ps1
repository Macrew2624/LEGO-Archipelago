# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoIndianaJones/*" -Force -Recurse
dotnet publish "./LegoIndianaJones.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoIndianaJones" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location