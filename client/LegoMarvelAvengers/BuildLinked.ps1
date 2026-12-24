# Set Working Directory
Split-Path $MyInvocation.MyCommand.Path | Push-Location
[Environment]::CurrentDirectory = $PWD

Remove-Item "$env:RELOADEDIIMODS/LegoMarvelAvengers/*" -Force -Recurse
dotnet publish "./LegoMarvelAvengers.csproj" -c Release -o "$env:RELOADEDIIMODS/LegoMarvelAvengers" /p:OutputPath="./bin/Release" /p:ReloadedILLink="true"

# Restore Working Directory
Pop-Location