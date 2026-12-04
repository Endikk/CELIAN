# Front of the SaaS B2B golden repo (spec 001, step 4). Build context:
# src/front/. Base images pinned by tag and digest (S01), both from Docker
# Hub, which dates its tags: Renovate counts the 7 days (research RS-05 and
# RS-18).
# - node 26.13.1, Active LTS, Alpine variant: build and tests only, never
#   deployed;
# - nginx 1.30.7, stable, alpine-slim variant: serves the built files under
#   the non-root user of the image, UID 101, on port 8080, as the restricted
#   profile wants (ADR-012, condition 9).
#
# Stages, all run by tests/unit/u02-front.sh except runtime alone:
# - deps: npm ci, locked to package-lock.json, no install script (.npmrc);
# - sources: deps and the sources;
# - build: type check, then the production build into dist/, without
#   network;
# - unit: U02 with Vitest, in the build image (research RS-06), without
#   network;
# - runtime: the image of the front;
# - serve-check: nginx -t under the non-root user, and a built page that
#   loads its code from files only, as the Content-Security-Policy of
#   nginx.conf requires;
# - test: needs unit and serve-check, keeps nothing;
# - lock, then lock-files: package-lock.json resolved anew (--update-locks).

FROM node:26.13.1-alpine@sha256:6bd9ab43c0ec0190ca7b2d193906cb8b7edf6e7f4afa43ddeccd6452710bffb5 AS node
WORKDIR /app
COPY package.json .npmrc ./

# Each package resolved anew must have been published more than 7 days ago
# (principle VI); packages already in package-lock.json stay as they are.
FROM node AS lock
COPY package*.json ./
RUN npm install --package-lock-only --min-release-age=7

FROM scratch AS lock-files
COPY --from=lock /app/package-lock.json /

# npm ci installs exactly the tree of package-lock.json, or fails if
# package.json asks for another one (research RS-18).
FROM node AS deps
COPY package-lock.json ./
RUN npm ci

FROM deps AS sources
COPY . .
# The sign-in that this build carries (ADR-019): oidc or none on the local target, google
# on gcp. The build writes it into the code and drops the other implementations, so the
# image of a target holds its own sign-in only. Empty or unknown, the front fails closed.
ARG AUTH_IMPL=oidc
ENV VITE_AUTH_IMPL=${AUTH_IMPL}

# From here on the code of the packages runs, native binaries included
# (TypeScript, Vite with Rolldown and lightningcss, Vitest): without network,
# so that a package turned malicious can neither fetch a second payload nor
# send anything out. npm ci above keeps the network and runs no package code
# (ignore-scripts in .npmrc). RUN --network needs Dockerfile syntax 1.3
# (https://docs.docker.com/reference/dockerfile/, read 2026-11-24); no syntax
# directive, so BuildKit uses its bundled frontend and pulls no other image.
FROM sources AS build
RUN --network=none npm run build

FROM sources AS unit
RUN --network=none npm test

FROM nginx:1.31.10-alpine-slim@sha256:c293b28729906d97fa5302fce3bd79bd27a3ea9a5d9604e21c6ff0ebf14549fc AS runtime
# No configuration script at start (templates, IPv6 listen, resolvers), no
# default site: nginx.conf below is the whole configuration.
RUN rm -f /docker-entrypoint.d/* /etc/nginx/conf.d/default.conf \
    && rm -rf /usr/share/nginx/html/*
# CVE-2026-124709 (HIGH, memory leak in the QUIC code of OpenSSL) is fixed in
# 3.5.9-r2 of libcrypto3 and libssl3. No nginx 1.30 alpine-slim image carries
# that release yet: 1.30.7 and 1.30.8 hold 3.5.9-r0 and 3.5.9-r1 (Trivy, read
# on 2026-12-01). apk add, not apk upgrade: apk-tools 3.0.9 of the image
# answers "not found" to a version pinned on apk upgrade. A floor, not an exact
# pin: the Alpine repository keeps only the latest revision of a package, and
# 3.5.9-r2 was gone within hours (an exact pin broke every build, E18-19). The
# build still fails if no version at or above r2 exists. Remove the line once a
# pinned base holds 3.5.9-r2 or later (tasks.md, E18-10).
RUN apk add --no-cache --upgrade 'libssl3>=3.5.9-r2' 'libcrypto3>=3.5.9-r2'
# CVE-2026-140044 (HIGH) hits busybox, busybox-binsh and ssl_client
# 1.37.0-r31 of this base and is fixed in 1.37.0-r32 (Trivy in the CI of PR
# #127, run 46874247984, 2026-12-02). Same floor rule as the OpenSSL line
# above. Remove once a pinned base holds 1.37.0-r32 or later (tasks.md, E18-20).
RUN apk add --no-cache --upgrade 'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32'
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
# The nginx user and group of the image, by number, so that the restricted
# profile can check runAsNonRoot (research RS-05).
USER 101:101
EXPOSE 8080

FROM runtime AS serve-check
RUN nginx -t \
    && if grep -o '<script[^>]*>' /usr/share/nginx/html/index.html | grep -v -q ' src='; then \
         echo "index.html holds an inline script, which the Content-Security-Policy of nginx.conf blocks." >&2; exit 1; \
       fi \
    && if grep -q '<style' /usr/share/nginx/html/index.html; then \
         echo "index.html holds an inline style, which the Content-Security-Policy of nginx.conf blocks." >&2; exit 1; \
       fi

FROM scratch AS test
COPY --from=unit /app/package.json /unit/
COPY --from=serve-check /etc/nginx/nginx.conf /serve-check/
