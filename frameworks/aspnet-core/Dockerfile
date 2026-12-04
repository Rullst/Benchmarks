# Resolve the NuGet packages and export packages.lock.json (CI uploads the
# `lockfile` stage's output; the image below builds from the committed file).
FROM mcr.microsoft.com/dotnet/sdk:10.0.404-noble@sha256:cf3f65c82e25016f002204a1940137934f5a368b4fa7084b6b744b08a4832eff AS resolve
WORKDIR /src
COPY AspNetCoreBench.csproj ./
RUN dotnet restore

FROM scratch AS lockfile
COPY --from=resolve /src/packages.lock.json /

# Release build, as in Microsoft's "Containerize a .NET app" Dockerfile:
# restore with the committed lockfile, then a framework-dependent publish.
FROM mcr.microsoft.com/dotnet/sdk:10.0.404-noble@sha256:cf3f65c82e25016f002204a1940137934f5a368b4fa7084b6b744b08a4832eff AS build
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

FROM mcr.microsoft.com/dotnet/aspnet:10.0.15-noble@sha256:446dbac5f41166b69462c29c109999b5bfc893993c4fe112cfe4a25e953272c5
WORKDIR /app
COPY --from=build /app ./
COPY --from=build /versions.txt /bench/versions.txt
RUN printf 'Microsoft.AspNetCore.App %s\n' "$(ls /usr/share/dotnet/shared/Microsoft.AspNetCore.App)" >> /bench/versions.txt \
    && cat /bench/versions.txt
EXPOSE 8080
USER $APP_UID
ENTRYPOINT ["dotnet", "AspNetCoreBench.dll"]
