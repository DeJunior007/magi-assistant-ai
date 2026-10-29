#!/bin/bash
# Baixa as libs JS (versões fixas) e o VRM de exemplo do spike; confere sha256.
# three 0.169.0 e @pixiv/three-vrm 3.1.0 (MIT); VRM1_Constraint_Twist_Sample.vrm (pixiv, VRM Public
# License 1.0: redistribuição e modificação permitidas, crédito desnecessário) — fora do git só pelo tamanho (10 MB).
set -euo pipefail
cd "$(dirname "$0")/web"
mkdir -p vendor models
J=https://cdn.jsdelivr.net/npm
pega() { [ -f "$2" ] || curl -sfL -o "$2" "$1"; }
pega $J/three@0.169.0/build/three.module.min.js vendor/three.module.min.js
pega $J/three@0.169.0/examples/jsm/loaders/GLTFLoader.js vendor/GLTFLoader.js
pega $J/three@0.169.0/examples/jsm/utils/BufferGeometryUtils.js vendor/BufferGeometryUtils.js
pega $J/@pixiv/three-vrm@3.1.0/lib/three-vrm.module.min.js vendor/three-vrm.module.min.js
pega https://raw.githubusercontent.com/pixiv/three-vrm/release/packages/three-vrm/examples/models/VRM1_Constraint_Twist_Sample.vrm models/VRM1_Constraint_Twist_Sample.vrm
sha256sum -c <<'SUMS'
c25b7930e570e9ec56173cd3b866ec8d2e10016630db3937efb439daf1cedbf6  vendor/BufferGeometryUtils.js
6f1719dcc6a179d30273dfb0de07a8c898a7981f7b08e600b446387f5967371f  vendor/GLTFLoader.js
f7cee3c7533449a1505cc12cb5128b89e3d4fd3d7ea62b05f9f5464a217472ee  vendor/three.module.min.js
bfc939b93b09c9a0cfdef5ff710c4c4b94c728903e204d7504ba05280919476a  vendor/three-vrm.module.min.js
12c2b97e95e700783a6a550dc0eee2d7880aeedccef9ae67bc4c5a2f0f2631a2  models/VRM1_Constraint_Twist_Sample.vrm
SUMS
