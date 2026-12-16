import { createVuetify } from 'vuetify'
import { aliases, mdi } from 'vuetify/iconsets/mdi-svg'
import { zhHans } from 'vuetify/locale'
import { ChevronDown } from '@lucide/vue'
import type { ThemeName } from '@/stores/ui'

const field = {
  variant: 'outlined',
  color: 'primary',
  density: 'compact',
  hideDetails: 'auto',
  rounded: 'lg',
}
const menuProps = {
  contentClass: 'sw-options',
  maxHeight: 296,
  offset: 5,
  maxWidth: 'min(460px, 94vw)',
}
const selection = { color: 'primary', density: 'compact', hideDetails: true }

export function createWorkspaceUi(theme: ThemeName) {
  return createVuetify({
    locale: { locale: 'zhHans', messages: { zhHans } },
    icons: { defaultSet: 'mdi', aliases: { ...aliases, dropdown: ChevronDown }, sets: { mdi } },
    theme: {
      defaultTheme: theme,
      themes: {
        light: {
          dark: false,
          colors: {
            background: '#f3f6fb',
            surface: '#ffffff',
            primary: '#036e99',
            'on-primary': '#ffffff',
            'on-background': '#0b1324',
            'on-surface': '#0b1324',
            error: '#c72b4a',
          },
        },
        dark: {
          dark: true,
          colors: {
            background: '#0b101a',
            surface: '#131c2a',
            primary: '#58d5eb',
            'on-primary': '#062033',
            'on-background': '#f1f5f9',
            'on-surface': '#f1f5f9',
            error: '#ff839f',
          },
        },
      },
    },
    defaults: {
      VBtn: { variant: 'outlined', rounded: 'lg', elevation: 0 },
      VTextField: field,
      VTextarea: { ...field, rows: 3 },
      VSelect: {
        ...field,
        itemColor: 'primary',
        listProps: { density: 'compact' },
        menuProps,
      },
      VAutocomplete: { ...field, menuProps },
      VDateInput: {
        ...field,
        inputFormat: 'yyyy-MM-dd',
        placeholder: '选择日期',
        clearable: true,
        prependIcon: '',
        prependInnerIcon: '$calendar',
        firstDayOfWeek: 1,
      },
      VSwitch: { ...selection, inset: true, size: 'small' },
      VRadioGroup: selection,
      VCheckboxBtn: { color: 'primary', density: 'compact' },
    },
  })
}
