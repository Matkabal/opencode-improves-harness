import { Plugin } from "@opencode/plugin"
import { install } from "./core.mjs"
export default Plugin.define({id:"opencode-progress-guard",async setup(ctx){await install(ctx,"progress")}})
