// Flat config: Nuxt's generated base (Vue, TypeScript, stylistic from nuxt.config) plus the stack rules
import vueA11y from 'eslint-plugin-vuejs-accessibility'
import withNuxt from './.nuxt/eslint.config.mjs'

// The two files that may call the network directly: the browser API client and the server client
const CLIENT_FILES = ['src/shared/api/apiClient.ts', 'server/utils/identityClient.ts']

export default withNuxt(
  vueA11y.configs['flat/recommended'],
  {
    files: ['**/*.{ts,vue}'],
    rules: {
      '@stylistic/quotes': ['error', 'single', { avoidEscape: true }],
      '@typescript-eslint/consistent-type-imports': ['error', { fixStyle: 'separate-type-imports' }],
      '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
      'no-restricted-properties': ['error',
        { object: 'process', property: 'client', message: 'Use import.meta.client' },
        { object: 'process', property: 'server', message: 'Use import.meta.server' }
      ],
      'no-restricted-syntax': ['error',
        {
          selector: 'CallExpression[callee.name=/^use(Lazy)?AsyncData$/][arguments.0.type=/FunctionExpression$/]:not([arguments.1.type=/FunctionExpression$/])',
          message: 'useAsyncData needs a key holding every parameter of the request'
        }
      ]
    }
  },
  {
    files: ['**/*.{ts,vue}'],
    ignores: CLIENT_FILES,
    rules: {
      'no-restricted-globals': ['error',
        { name: '$fetch', message: 'Requests go through the API client (src/shared/api)' },
        { name: 'fetch', message: 'Requests go through the API client (src/shared/api)' }
      ],
      'no-restricted-syntax': ['error',
        {
          selector: 'CallExpression[callee.name=/^use(Lazy)?AsyncData$/][arguments.0.type=/FunctionExpression$/]:not([arguments.1.type=/FunctionExpression$/])',
          message: 'useAsyncData needs a key holding every parameter of the request'
        },
        {
          selector: 'CallExpression[callee.name=/^use(Lazy)?Fetch$/]',
          message: 'Requests go through the API client (src/shared/api)'
        }
      ]
    }
  },
  {
    files: ['**/*.vue'],
    rules: {
      'max-lines': ['error', { max: 200, skipBlankLines: true, skipComments: true }],
      'vue/no-multiple-template-root': 'off',
      'vue/block-lang': ['error', { script: { lang: 'ts' } }],
      'vue/block-order': ['error', { order: ['script', 'template', 'style'] }],
      'vue/component-api-style': ['error', ['script-setup']],
      'vue/define-macros-order': ['error', { order: ['defineOptions', 'defineProps', 'defineEmits', 'defineModel'] }],
      'vue/define-props-declaration': ['error', 'type-based'],
      'vue/define-emits-declaration': ['error', 'type-based'],
      'vue/custom-event-name-casing': ['error', 'camelCase'],
      'vue/component-name-in-template-casing': ['error', 'PascalCase', { registeredComponentsOnly: false }],
      'vue/no-undef-components': ['error', { ignorePatterns: ['^Nuxt', '^ClientOnly$'] }],
      'vue/no-mutating-props': 'error',
      'vue/no-use-v-if-with-v-for': 'error',
      'vue/no-v-html': 'error',
      'vue/require-explicit-emits': 'error',
      // UiField links its label by `for` to a control passed in the slot
      'vuejs-accessibility/label-has-for': ['error', { required: { some: ['nesting', 'id'] } }]
    }
  }
)
