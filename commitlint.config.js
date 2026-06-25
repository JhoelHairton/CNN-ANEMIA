// Conventional Commits para anemia-cnn-provenance (Ruta B)
// Instalar: npm install -g @commitlint/cli @commitlint/config-conventional

module.exports = {
  extends: ['@commitlint/config-conventional'],
  rules: {
    // Tipos permitidos: tecnicos + scopes por OE
    'type-enum': [
      2,
      'always',
      [
        'feat',     // funcionalidad nueva
        'fix',      // bug fix
        'docs',     // documentacion
        'style',    // formato sin cambio funcional
        'refactor', // reescritura sin cambio funcional
        'perf',     // mejora de performance
        'test',     // tests
        'build',    // build, dependencias
        'ci',       // CI configuration
        'chore',    // mantenimiento
        'revert',   // revertir commit
      ],
    ],
    'scope-enum': [
      2,
      'always',
      [
        '',         // sin scope
        'oe0',      // setup Docker + Git
        'oe1',      // preprocesamiento
        'oe2',      // CNN + cuantizacion
        'oe3',      // fusion + ablacion
        'oe4',      // XAI
        'oe5',      // app Android
        'oe6',      // provenance criptografico
        'oe7',      // dashboard
        'oe8',      // evaluacion
        'docs',     // documentacion general
        'adr',      // architecture decision records
        'docker',   // docker / compose
        'ci',       // github actions
        'deps',     // dependencias
      ],
    ],
    'subject-case': [2, 'always', 'lower-case'],
    'subject-empty': [2, 'never'],
    'subject-max-length': [2, 'always', 80],
    'subject-full-stop': [2, 'never', '.'],
    'header-max-length': [2, 'always', 100],
    'body-leading-blank': [1, 'always'],
    'footer-leading-blank': [1, 'always'],
  },
};
