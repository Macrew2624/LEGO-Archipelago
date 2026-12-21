# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoStarWarsTCS/*" -Force -Recurse
dotnet publish "./LegoStarWarsTCS.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoStarWarsTCS" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location