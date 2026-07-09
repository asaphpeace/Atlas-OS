import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import './style/tokens.css'

createApp(App).use(createPinia()).mount('#app')
