# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoMovie/*" -Force -Recurse
dotnet publish "./LegoMovie.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoMovie" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location