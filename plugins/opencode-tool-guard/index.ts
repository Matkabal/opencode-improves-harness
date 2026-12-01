import { Plugin } from "@opencode/plugin"
import { install } from "./core.mjs"
export default Plugin.define({id:"opencode-tool-guard",async setup(ctx){await install(ctx,"tool")}})
