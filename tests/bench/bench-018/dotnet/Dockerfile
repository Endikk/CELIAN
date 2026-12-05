# BENCH-018, option A: image of the ASP.NET Core 10 prototype. Build context:
# this folder. Same base images, pinned by the same digests, as
# golden/saas-b2b/src/Api/Dockerfile (ADR-018, research RS-18 of spec 001): the
# SDK 10.0.404 and, for the runtime, ASP.NET Core 10.0.15 on Ubuntu 24.04
# chiseled (no shell, no package manager, no ICU, no tzdata).
# Stages: lock-files (packages.lock.json resolved anew, written out with
# docker build --target lock-files --output), then build, publish, runtime.

FROM mcr.microsoft.com/dotnet/sdk:10.0.404@sha256:bef136a371963aaa46ec97882845ef6f54dec15728bb4b128b1c2a400ffbc9b4 AS sdk
WORKDIR /src
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=true
COPY nuget.config Api.csproj ./

FROM sdk AS lock
RUN dotnet restore Api.csproj

FROM scratch AS lock-files
COPY --from=lock /src/packages.lock.json /

FROM sdk AS publish
COPY packages.lock.json ./
RUN dotnet restore Api.csproj --locked-mode
COPY Program.cs ./
RUN dotnet publish Api.csproj --configuration Release --no-restore --output /app

FROM mcr.microsoft.com/dotnet/aspnet:10.0.15-noble-chiseled@sha256:bcdfe6b8e923ad3d05f01dfa805ab97c99d742823ce030856002a6db38122712 AS runtime
WORKDIR /app
COPY --from=publish /app .
# UID 1654 (APP_UID of the image); Kestrel listens on 8080 (ASPNETCORE_HTTP_PORTS).
USER $APP_UID
ENTRYPOINT ["dotnet", "Api.dll"]
