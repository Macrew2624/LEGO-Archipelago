# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoLotr/*" -Force -Recurse
dotnet publish "./LegoLotr.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoLotr" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location