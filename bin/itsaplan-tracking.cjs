#!/usr/bin/env node

const { spawnSync } = require('node:child_process');
const path = require('node:path');
const { version } = require('../package.json');

const help = `Bakelor It’s a Plan · Kurulum

Kullanım
  itsaplan-tracking [install] [--clients İSTEMCİ ...] [--latest | --upgrade]

  itsaplan-tracking sync {open,capture,record,plan,status,flush,pause,resume} --workspace PROJE
  itsaplan-tracking sync capture --key İŞ --url YEREL_ADRES --selector SEÇİCİ
  itsaplan-tracking sync plan --key PLAN --phase FAZ --goal HEDEF --workspace PROJE
  itsaplan-tracking sync record --help

  --clients  codex, gemini, antigravity veya claude. Varsayılanı dört istemci.
  --latest   GitHub’daki son kararlı sürümü bulur ve kurar.
  --upgrade  Mevcut ortak skill kopyasını bu sürüme günceller.
  --help     Bu yardımı gösterir.
  --version  Paket sürümünü gösterir.

Kurulum Python 3.9 veya üzerini gerektirir.`;

function findPython() {
  const candidates = process.platform === 'win32'
    ? [['py', '-3'], ['python'], ['python3']]
    : [['python3'], ['python']];

  return candidates.find(([command, ...flags]) => {
    const probe = spawnSync(command, [
      ...flags, '-c', 'import sys; sys.exit(sys.version_info < (3, 9))',
    ], { stdio: 'ignore', timeout: 5000 });
    return probe.status === 0;
  });
}

function main(args) {
  const sync = args[0] === 'sync';
  if (sync || args[0] === 'install') args = args.slice(1);
  if (!sync && (args.includes('--help') || args.includes('-h'))) {
    console.log(help);
    return 0;
  }
  if (args.length === 1 && args[0] === '--version') {
    console.log(version);
    return 0;
  }

  const python = findPython();
  if (!python) {
    console.error('Python 3.9 veya üzeri bulunamadı. Kurup terminali yeniden açtıktan sonra aynı komutu çalıştır.');
    return 1;
  }

  const [command, ...flags] = python;
  const script = path.join(__dirname, '..', 'scripts', sync ? 'sync.py' : 'install.py');
  const result = spawnSync(command, [...flags, '-X', 'utf8', '-B', script, ...args], { stdio: 'inherit' });
  if (result.error) {
    console.error(`İşlem başlatılamadı. ${result.error.message}`);
    return 1;
  }
  if (!sync && result.status === 0) {
    console.log('İlk kullanım için projeni aç ve yeni bir sohbette “Bu projeyi It’s a Plan ile takip et” de.');
  }
  return result.status ?? 1;
}

process.exitCode = main(process.argv.slice(2));
