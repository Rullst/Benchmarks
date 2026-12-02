# Build the executable jar with Maven. Maven has no lockfile: the Spring Boot
# parent pins every dependency and plugin version (see README.md).
FROM maven:3.10.0-eclipse-temurin-26-noble@sha256:69a6c37f0a91fca2c9d0cdd684c9c0ea7b1bc00d4196749c24440b2e02ad163d AS build
WORKDIR /src
COPY pom.xml ./
COPY src ./src
RUN mvn --batch-mode --no-transfer-progress package

# Extract the jar into layers, as in the Dockerfile of the Spring Boot
# reference documentation ("Packaging Spring Boot Applications > Container
# Images > Dockerfiles"), with Eclipse Temurin in place of Liberica.
FROM eclipse-temurin:26.0.2.1_1-jre-noble@sha256:adfd44c114916dc79fa9a24087fbac34252096edb9892d1c2d9d82db3f8947b3 AS builder
WORKDIR /builder
COPY --from=build /src/target/app.jar application.jar
RUN java -Djarmode=tools -jar application.jar extract --layers --destination extracted
# Record the resolved versions of the main libraries for the results.
RUN find extracted -name '*.jar' -printf '%f\n' \
    | sed -nE 's/^(spring-boot|spring-webmvc|spring-data-jpa|hibernate-core|hibernate-validator|spring-security-web|HikariCP|thymeleaf|tomcat-embed-core|jackson-databind|postgresql)-([0-9][^-]*)\.jar$/\1 \2/p' \
    | sort > versions.txt \
    && echo "java ${JAVA_VERSION#jdk-}" >> versions.txt \
    && cat versions.txt

FROM eclipse-temurin:26.0.2.1_1-jre-noble@sha256:adfd44c114916dc79fa9a24087fbac34252096edb9892d1c2d9d82db3f8947b3
WORKDIR /application
COPY --from=builder /builder/extracted/dependencies/ ./
COPY --from=builder /builder/extracted/spring-boot-loader/ ./
COPY --from=builder /builder/extracted/snapshot-dependencies/ ./
COPY --from=builder /builder/extracted/application/ ./
COPY --from=builder /builder/versions.txt /bench/versions.txt
EXPOSE 8080
# No JVM flags: the JVM sizes its heap and picks its collector from the
# container's 2 vCPUs and 2 GiB (see README.md).
ENTRYPOINT ["java", "-jar", "application.jar"]
