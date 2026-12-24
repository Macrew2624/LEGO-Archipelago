# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoCityUndercover/*" -Force -Recurse
dotnet publish "./LegoCityUndercover.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoCityUndercover" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location