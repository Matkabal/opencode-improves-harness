import { Plugin } from "@opencode/plugin"
import { installGuard } from "./src/guard.js"
export default Plugin.define({id:"opencode-research-guard",setup:installGuard})
