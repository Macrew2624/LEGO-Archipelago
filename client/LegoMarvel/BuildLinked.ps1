# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoMarvel/*" -Force -Recurse
dotnet publish "./LegoMarvel.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoMarvel" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location