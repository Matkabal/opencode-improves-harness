import { Plugin } from "@opencode/plugin"
import { install } from "./core.mjs"
export default Plugin.define({id:"opencode-harness-evidence",async setup(ctx){await install(ctx)}})
