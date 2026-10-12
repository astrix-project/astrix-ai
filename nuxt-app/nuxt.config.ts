// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2024-04-03',
  devtools: { enabled: true },
  modules: [],
  css: ['~/assets/css/main.css'],
  postcss: {
    plugins: {
      tailwindcss: {},
      autoprefixer: {},
    },
  },
  app: {
    head: {
      title: 'Astrix AI - AST & Derleyici Destekli Güvenli Ajan Studio',
      meta: [
        { name: 'description', content: 'Yapay zeka halüsinasyonlarını engelleyen AST ve derleyici denetimli kapalı döngü güvenli ajan platformu.' }
      ],
      link: [
        { rel: 'stylesheet', href: 'https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600&family=Inter:wght@400;500;600;700&display=swap' }
      ]
    }
  }
})
