<template>
  <div class="min-h-screen flex flex-col bg-black text-white selection:bg-white selection:text-black">
    <!-- Apple Minimal Header -->
    <header class="border-b border-white/10 bg-black/80 backdrop-blur-xl sticky top-0 z-50">
      <div class="max-w-5xl mx-auto px-6 h-14 flex items-center justify-between">
        <div class="flex items-center space-x-3">
          <div class="w-7 h-7 rounded-full bg-white text-black flex items-center justify-center font-bold text-xs">
            A
          </div>
          <span class="font-semibold text-sm tracking-tight text-white/90">Astrix AI</span>
        </div>

        <div class="flex items-center space-x-2">
          <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
          <span class="text-xs text-neutral-400 font-medium">Akıllı Derleyici Aktif</span>
        </div>
      </div>
    </header>

    <!-- Main Content Area -->
    <main class="flex-1 max-w-5xl w-full mx-auto p-6">
      <NuxtPage />
    </main>

    <!-- Apple Minimal Footer -->
    <footer class="border-t border-white/10 bg-black py-8 text-center text-xs text-neutral-500">
      <p>Astrix AI — Yapay zekadan hatasız ve derlenebilir kod sentezi.</p>
    </footer>
  </div>
</template>
