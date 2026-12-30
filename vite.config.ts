import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import fs from 'node:fs'
import path from 'node:path'

const APP_VERSION = '2.8.0'
const BUILD_TIME = Date.now()

function versionPlugin() {
  return {
    name: 'generate-version-json',
    buildStart() {
      const versionData = {
        version: APP_VERSION,
        buildTime: BUILD_TIME,
        buildDate: new Date().toLocaleString('zh-TW', { timeZone: 'Asia/Taipei' }),
        features: [
          '更新「資料庫管理系統」為 115-1 期末考試選擇題完整題庫 (共 64 題)',
          '題目與選項支援行內程式碼（`code`）高亮排版，IP、指令與數據更清晰易讀',
          '收錄「進階Python程式設計」(87題)、「物聯網智慧應用及技術」(100題)、「資訊安全導論」(100題) 與「資料庫管理系統」(64題)',
          '先看題目題號浮動目錄視窗與自動版本更新檢查'
        ]
      }
      const versionFile = path.resolve(__dirname, 'public/version.json')
      fs.writeFileSync(versionFile, JSON.stringify(versionData, null, 2), 'utf-8')
      console.log(`[VersionPlugin] Generated version.json: v${APP_VERSION} (${new Date(BUILD_TIME).toISOString()})`)
    }
  }
}

// https://vitejs.dev/config/
export default defineConfig({
  define: {
    __APP_BUILD_TIME__: JSON.stringify(BUILD_TIME),
    __APP_VERSION__: JSON.stringify(APP_VERSION)
  },
  plugins: [
    react(),
    versionPlugin(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: [
        'favicon.svg',
        'apple-touch-icon.png',
        'pwa-192x192.png',
        'pwa-512x512.png',
        'pwa-512x512-maskable.png',
        'data/*.json'
      ],
      manifest: {
        name: 'MidtermAce | 期中證照模擬測驗與刷題系統',
        short_name: 'MidtermAce',
        description: '支援 進階Python程式設計、物聯網智慧應用及技術、資訊安全導論 與 資料庫管理系統 之全功能離線模擬測驗與刷題系統',
        theme_color: '#2563eb',
        background_color: '#f8fafc',
        display: 'standalone',
        orientation: 'portrait-primary',
        start_url: './',
        scope: './',
        icons: [
          {
            src: 'pwa-192x192.png',
            sizes: '192x192',
            type: 'image/png'
          },
          {
            src: 'pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png'
          },
          {
            src: 'pwa-512x512-maskable.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable'
          }
        ]
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,jpg,jpeg,svg,json}'],
        globIgnores: ['**/version.json'],
        maximumFileSizeToCacheInBytes: 15 * 1024 * 1024, // 15MB to cover all images and questions
        runtimeCaching: [
          {
            urlPattern: ({ url }) => url.pathname.endsWith('version.json'),
            handler: 'NetworkOnly'
          },
          {
            urlPattern: ({ url }) => url.pathname.endsWith('.json'),
            handler: 'NetworkFirst',
            options: {
              cacheName: 'midterm-ace-data-cache',
              networkTimeoutSeconds: 3,
              expiration: {
                maxEntries: 50,
                maxAgeSeconds: 60 * 60 * 24 * 30 // 30 Days
              }
            }
          },
          {
            urlPattern: ({ url }) => url.pathname.includes('/images/'),
            handler: 'CacheFirst',
            options: {
              cacheName: 'midterm-ace-images-cache',
              expiration: {
                maxEntries: 300,
                maxAgeSeconds: 60 * 60 * 24 * 30 // 30 Days
              }
            }
          }
        ]
      }
    })
  ],
  base: './',
  server: {
    port: 3000,
    open: true
  }
})
