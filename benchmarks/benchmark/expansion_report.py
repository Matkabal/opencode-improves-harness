from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results'/'v1.1-20261127'
def main():
 p=OUT/'expansion_campaign.json';s=json.loads(p.read_text(encoding='utf-8-sig'))
 (OUT/'EXPANSION_REPORT.md').write_text('# Expansion report\n\n'+json.dumps(s,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
