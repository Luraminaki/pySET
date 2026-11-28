#! /usr/bin/env bash

# Run from the root of an existing clone: it checks out BRANCH_OR_TAG there (fetching from that
# clone's own remotes), builds the frontend and zips the release into ${DEST}.zip.
# TODO(dead?): REPO and INSTALL_DIR are not used by anything below (no clone is made).
REPO="git@github.com:Luraminaki/pySET.git"
BRANCH_OR_TAG="main"
INSTALL_DIR="pySET"
DEST="pySET"

echo "Generating ${DEST}.zip from ${BRANCH_OR_TAG} of the current clone"

git fetch --all -p
git checkout ${BRANCH_OR_TAG}
git pull

cd flask
npm install
npm run generate
cd ..

rm -f ${DEST}.zip
# `npm run generate` writes the built site straight to flask/dist (see nuxt.config.ts's
# nitro.output.publicDir and pyset/server_app.py, which serves the app from flask/dist) -- a
# real, populated directory, not a symlink, so this just zips it directly.
# Note: pyset/* is taken as is, so any __pycache__ directories under it end up in the zip too.
zip -qr ${DEST}.zip ./{README.md,INSTALL.md,pyproject.toml,config.json,.env.example,pyset/*,gunicorn/*.py} ./flask/dist/*
echo "Done !"
