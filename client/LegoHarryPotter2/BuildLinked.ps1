# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoHarryPotter2/*" -Force -Recurse
dotnet publish "./LegoHarryPotter2.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoHarryPotter2" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location