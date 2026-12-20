/// <reference types="vite/client" />

import type { t } from "./i18n";

declare module "vue" {
  interface ComponentCustomProperties {
    $t: typeof t;
  }
}

declare module "*.vue" {
  import type { DefineComponent } from "vue";

  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>;
  export default component;
}
