from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results'/'v1.1-20261127'
def main():
 blobs=Path(r'C:\Users\Gamer\.ollama\models\blobs');items=[{'name':p.name,'bytes':p.stat().st_size}for p in blobs.glob('*')if p.is_file()and p.stat().st_size>1_000_000_000]
 (OUT/'QUANTIZATION_FEASIBILITY.md').write_text('# Quantization feasibility\n\nLocal blobs discovered; model/revision equivalence must be proven before comparison.\n\n```json\n'+json.dumps(items,indent=2)+'\n```\n',encoding='utf8')
if __name__=='__main__':main()
