<template>
  <main id="main-content" class="shell page-section">
    <div class="panel empty-state">
      <h1>此页面不可用</h1>
      <p>链接可能已失效，或当前账号没有访问权限。</p>
      <RouterLink class="button button-primary" :to="{ name: 'browse' }">返回首页</RouterLink>
    </div>
  </main>
</template>
