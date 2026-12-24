# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoBatman3/*" -Force -Recurse
dotnet publish "./LegoBatman3.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoBatman3" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location