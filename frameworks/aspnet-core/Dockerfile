# Resolve the NuGet packages and export packages.lock.json (CI uploads the
# `lockfile` stage's output; the image below builds from the committed file).
FROM mcr.microsoft.com/dotnet/sdk:10.0.405-noble@sha256:1c547a334138af68cb39bc40ac7cb312d805818994691ac7bd4548340947a0fa AS resolve
WORKDIR /src
COPY AspNetCoreBench.csproj ./
RUN dotnet restore

FROM scratch AS lockfile
COPY --from=resolve /src/packages.lock.json /

# Release build, as in Microsoft's "Containerize a .NET app" Dockerfile:
# restore with the committed lockfile, then a framework-dependent publish.
FROM mcr.microsoft.com/dotnet/sdk:10.0.405-noble@sha256:1c547a334138af68cb39bc40ac7cb312d805818994691ac7bd4548340947a0fa AS build
WORKDIR /src
COPY AspNetCoreBench.csproj packages.lock.json ./
RUN dotnet restore --locked-mode
COPY Program.cs appsettings.json ./
COPY Pages ./Pages
RUN dotnet publish --no-restore --configuration Release --output /app
# Record the resolved versions of the main packages for the results.
RUN awk '/^      "[^"]+": \{$/ { name = $1; gsub(/[":]/, "", name) } \
         /^        "resolved": / { version = $2; gsub(/[",]/, "", version); print name, version }' \
        packages.lock.json \
    | grep -E '^(Microsoft\.EntityFrameworkCore|Microsoft\.EntityFrameworkCore\.Relational|Npgsql|Npgsql\.EntityFrameworkCore\.PostgreSQL|BCrypt\.Net-Next) ' \
    | sort > /versions.txt \
    && cat /versions.txt

FROM mcr.microsoft.com/dotnet/aspnet:10.0.16-noble@sha256:a84a78a01d38f9fe54058562a507c0fc24f9193625a4d3df124755a985d14d72
WORKDIR /app
COPY --from=build /app ./
COPY --from=build /versions.txt /bench/versions.txt
RUN printf 'Microsoft.AspNetCore.App %s\n' "$(ls /usr/share/dotnet/shared/Microsoft.AspNetCore.App)" >> /bench/versions.txt \
    && cat /bench/versions.txt
EXPOSE 8080
USER $APP_UID
ENTRYPOINT ["dotnet", "AspNetCoreBench.dll"]
