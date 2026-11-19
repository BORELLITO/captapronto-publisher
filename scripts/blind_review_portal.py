"""Generate a private offline/mobile CAPTAPRONTO review form from blinded JPEGs.

Static HTML only; embeds no sensitive tokens, uses no APIs or network requests.
An exported JSON is an untrusted review *claim*, never authorization to publish.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.blind_review_intake import assert_packet, check_intake


class PortalError(ValueError):
    pass


def build_portal(packet_file: Path, template_file: Path, target: Path,
                 *, root: Path = ROOT) -> dict:
    permitted = (root / "reports").resolve()
    if not target.resolve().is_relative_to(permitted):
        raise PortalError("Offline reviewer HTML must stay under reports/.")
    packet = json.loads(packet_file.read_text(encoding="utf-8"))
    template = json.loads(template_file.read_text(encoding="utf-8"))
    state = assert_packet(packet)
    # Verify the exact JPEG previews that the offline HTML will actually load.
    preview_root = packet_file.parent.resolve()
    verified_on_disk = 0
    for case in packet["cases"]:
        for item in case["media"]:
            name = item["mobile_preview"]
            if not name:
                continue
            path = (preview_root / name).resolve()
            if not path.is_relative_to(preview_root) or not path.is_file():
                raise PortalError("Preview file is missing or escapes the packet.")
            if hashlib.sha256(path.read_bytes()).hexdigest() != item["mobile_preview_sha256"]:
                raise PortalError("Preview JPEG hash is not equal to the bound manifest.")
            with Image.open(path) as image:
                if image.format != "JPEG" or image.size != (360, 450):
                    raise PortalError("Preview JPEG encoding or mobile geometry invalid.")
                image.verify()
            verified_on_disk += 1
    if verified_on_disk != state["preview_count"]:
        raise PortalError("Not all declared previews are present and verified.")
    intake = check_intake(packet, template)
    if intake["reviewed_cases"] != 0:
        raise PortalError("Portal must never embed an already completed review.")
    clean_packet = {
        "account": packet["account"],
        "status": packet["status"],
        "cases": packet["cases"],
        "checks": packet["review_checks"],
        "previews": packet["mobile_previews_verified"],
    }
    data64 = base64.b64encode(json.dumps(clean_packet, ensure_ascii=False).encode()).decode()
    form64 = base64.b64encode(json.dumps(template, ensure_ascii=False).encode()).decode()
    html = r"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAPTAPRONTO • Revisão cega offline</title>
<style>
:root{font-family:system-ui,-apple-system,Segoe UI,sans-serif;background:#f5f1e9;color:#101719}
*{box-sizing:border-box}body{margin:0}header{background:#123b43;color:white;padding:22px 16px}
header h1{margin:4px 0 8px;font-size:1.45rem}header p{margin:0;line-height:1.5;color:#e5e9e7}
main{max-width:960px;margin:auto;padding:16px}.warning{border-left:4px solid #be531f;padding:14px;background:white;margin:12px 0 20px;line-height:1.45}
article{border:1px solid #d3d4cc;background:#fff;border-radius:14px;padding:16px;margin-bottom:20px}
h2{font-size:1.16rem;overflow-wrap:anywhere;margin:0 0 12px}.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(125px,1fr));gap:10px}
figure{margin:0}figure img{width:100%;height:auto;aspect-ratio:4/5;object-fit:cover;border:1px solid #d7dfde;border-radius:7px}
figcaption{font-size:.76rem;color:#53605c;margin-top:5px}small,.muted{color:#53605c}label{display:block;margin:12px 0 5px;font-size:.9rem;font-weight:650}
select,textarea,input{width:100%;padding:11px;border:1px solid #aeb9b4;border-radius:7px;background:#fff;color:#101719;font:inherit;min-height:42px}
textarea{min-height:82px}fieldset{border:0;padding:0;margin:10px 0}fieldset legend{font-weight:700;font-size:.92rem}
.checklist{display:grid;grid-template-columns:1fr;gap:7px}.checkrow{display:grid;grid-template-columns:1fr 110px;align-items:center;gap:12px;border-top:1px solid #e7e9e7;padding:6px 0}
.checkrow label{margin:0;font-size:.84rem;font-weight:500}.checkrow select{min-height:38px;padding:5px}
@media(min-width:720px){.checklist{grid-template-columns:1fr 1fr}.gallery{grid-template-columns:repeat(4,1fr)}}
button{border:0;background:#123b43;color:white;font-weight:700;font-size:1rem;border-radius:9px;padding:14px 18px;cursor:pointer;width:100%}
button:disabled{background:#909b97;cursor:not-allowed}footer{padding:20px 0 35px;line-height:1.5}
:focus-visible{outline:3px solid #e56a35;outline-offset:2px}
</style></head>
<body>
<header><h1>CAPTAPRONTO • Avaliação visual cega</h1><p>5 publicações • 20 JPEGs • preenchimento offline, sem login, sem envio automático e sem autorizar publicação.</p></header>
<main>
<div class="warning" id="readiness" role="status"></div>
<section aria-label="Identificação do parecer">
<label for="reviewer">Referência do avaliador independente</label><input id="reviewer" maxlength="500" autocomplete="off" placeholder="Nome ou identificador verificável do parecer">
<label for="proof">Referência externa de comprovação</label><input id="proof" maxlength="500" autocomplete="off" placeholder="Documento, protocolo ou evidência da revisão">
</section>
<div id="cases"></div>
<button id="export" type="button">Exportar parecer JSON (sem publicar)</button>
<p id="message" role="alert" class="muted"></p>
<footer>Este formulário apenas registra uma opinião para auditoria posterior. Não representa liberação de direitos, aprovação humana confirmada ou autorização de postagem. As miniaturas 360px são auxiliares; os JPEGs originais também precisam ser examinados.</footer>
</main>
<script type="application/json" id="source">__DATA__</script>
<script type="application/json" id="blank">__FORM__</script>
<script>
(function(){
'use strict';
const decode = id => {
 const bytes = Uint8Array.from(atob(document.getElementById(id).textContent), c => c.charCodeAt(0));
 return JSON.parse(new TextDecoder().decode(bytes));
};
const packet=decode('source'), template=decode('blank');
const ready=packet.status==='READY_FOR_INDEPENDENT_DIAGNOSTIC_REVIEW'&&packet.previews===20;
document.getElementById('readiness').textContent=ready ?
  'REVISÃO DIAGNÓSTICA: todas as 20 miniaturas estão disponíveis. Antes de decidir, confira também cada JPEG original; não avalie licenças apenas pelas imagens.' :
  'PACOTE INCOMPLETO: este conjunto não contém as 20 miniaturas. O envio de parecer está bloqueado; não presuma aprovação.';
const descriptions = {
 hierarchy_and_optical_balance:'Hierarquia e equilíbrio óptico',
 mobile_360px_legibility:'Legibilidade no celular (360px)',
 no_clipped_text_or_collisions:'Texto sem corte, colisão nem sobreposição',
 official_brand_and_logo:'Marca e logo oficiais',
 photo_topic_coherence:'Fotografia coerente com a pauta',
 plausible_truthful_copy:'Texto plausível e verificável',
 visual_originality_no_repetition:'Originalidade, sem repetição indevida',
 premium_documentary_appearance:'Aparência editorial premium e natural'
};
const create=(tag,cls,text)=>{
 const e=document.createElement(tag);if(cls)e.className=cls;
 if(text!==undefined)e.textContent=text;return e;
};
packet.cases.forEach((item,index)=>{
 const block=create('article');block.dataset.caseId=item.case_id;
 block.appendChild(create('h2','',String(index+1)+' · '+item.case_id+' ('+item.format+')'));
 const gallery=create('div','gallery');
 item.media.forEach((slide,i)=>{
  const figure=create('figure');
  if(slide.mobile_preview){
   const img=create('img');img.loading='lazy';img.src=slide.mobile_preview;img.alt='Caso '+(index+1)+' slide '+(i+1);
   figure.appendChild(img);
  }else{figure.appendChild(create('div','muted','Imagem não disponível'));}
  figure.appendChild(create('figcaption','',String(i+1)+' / '+item.slide_count));
  gallery.appendChild(figure);
 });
 block.appendChild(gallery);
 const label=create('label','','Julgamento estético');block.appendChild(label);
 const verdict=create('select');verdict.className='verdict';
 [['','Não avaliado'],['SUITABLE','Adequado (não é aprovação de publicação)'],
 ['NEEDS_REVISION','Precisa de correção'],['UNSUITABLE','Inadequado'],
 ['ABSTAIN','Não tenho elementos para avaliar']].forEach(([key,value])=>{
   const o=document.createElement('option');o.value=key;o.textContent=value;verdict.appendChild(o);
 });
 block.appendChild(verdict);
 const field=create('fieldset');field.appendChild(create('legend','','Critérios específicos'));
 const rows=create('div','checklist');
 packet.checks.forEach(key=>{
  const row=create('div','checkrow');
  const text=create('label','',descriptions[key]||key);
  const select=create('select');select.dataset.check=key;
  [['','Não avaliado'],['true','Atende'],['false','Não atende']].forEach(([value,description])=>{
    const opt=document.createElement('option');opt.value=value;opt.textContent=description;select.appendChild(opt);
  });
  row.appendChild(text);row.appendChild(select);rows.appendChild(row);
 });
 field.appendChild(rows);block.appendChild(field);
 block.appendChild(create('label','','Observações e ajustes necessários'));
 const notes=create('textarea');notes.className='notes';notes.maxLength=1800;notes.placeholder='Problema concreto, slide e sugestão de melhoria';block.appendChild(notes);
 block.appendChild(create('label','','Referências sobre direitos (se houver)'));
 const rights=create('textarea');rights.className='rights';rights.maxLength=1000;rights.placeholder='Não preencher com suposições ou parecer genérico';block.appendChild(rights);
 document.getElementById('cases').appendChild(block);
});
document.getElementById('export').disabled=!ready;
document.getElementById('export').addEventListener('click',()=>{
 const msg=document.getElementById('message');
 msg.textContent='';
 const reviewer=document.getElementById('reviewer').value.trim();
 const proof=document.getElementById('proof').value.trim();
 if(!reviewer||!proof){msg.textContent='Informe a referência do avaliador e a comprovação externa.';return;}
 const form=JSON.parse(JSON.stringify(template));
 form.reviewer_reference=reviewer;form.reviewer_proof=proof;
 form.reviewed_at=new Date().toISOString();
 const cards=[...document.querySelectorAll('article[data-case-id]')];
 for(let i=0;i<cards.length;i++){
  const block=cards[i],entry=form.cases.find(x=>x.case_id===block.dataset.caseId);
  const verdict=block.querySelector('.verdict').value;
  if(!entry){msg.textContent='Caso desconhecido; revisão bloqueada.';return;}
  if(!verdict){msg.textContent='Escolha um julgamento para todos os cinco casos.';return;}
  const checks={};
  block.querySelectorAll('select[data-check]').forEach(el=>{
   checks[el.dataset.check]=el.value===''?null:el.value==='true';
  });
  const observations=block.querySelector('.notes').value.trim();
  const rights=block.querySelector('.rights').value.trim();
  if(verdict==='SUITABLE'&&Object.values(checks).some(x=>x!==true)){
   msg.textContent='Caso '+(i+1)+': marque todos os 8 critérios como atende para classificar como adequado.';return;
  }
  if(['NEEDS_REVISION','UNSUITABLE'].includes(verdict)&&
       (!Object.values(checks).some(x=>x===false)||!observations)){
   msg.textContent='Caso '+(i+1)+': indique critério não atendido e descreva o motivo.';return;
  }
  if(verdict==='ABSTAIN'&&!observations){
   msg.textContent='Caso '+(i+1)+': descreva por que não foi possível avaliar.';return;
  }
  entry.judgment=verdict;entry.checks=checks;
  entry.observations=observations||null;
  entry.rights_source_evidence=rights||null;
 }
 const bytes=new Blob([JSON.stringify(form,null,2)],{type:'application/json'});
 const url=URL.createObjectURL(bytes), a=document.createElement('a');
 a.href=url;a.download='captapronto_parecer_cega_sem_liberacao.json';
 document.body.appendChild(a);a.click();a.remove();
 URL.revokeObjectURL(url);
 msg.textContent='Parecer exportado. O JSON não foi enviado nem verificado de forma independente. Entregue-o ao responsável para auditoria.';
});
})();
</script></body></html>
"""
    html = html.replace("__DATA__", data64).replace("__FORM__", form64)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    return {"status": "LOCAL_HTML_CREATED_NO_REVIEW",
            "mobile_previews_verified_on_disk": verified_on_disk,
            "ready_for_diagnostic_entry": state["preview_complete"],
            "html_path": str(target), "can_publish": False}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet", type=Path,
                        default=ROOT / "reports/blind_visual_review_v1/blind_review_packet.json")
    parser.add_argument("--template", type=Path,
                        default=ROOT / "reports/blind_visual_review_v1/unsigned_review_template.json")
    parser.add_argument("--out", type=Path,
                        default=ROOT / "reports/blind_visual_review_v1/reviewer_offline.html")
    args = parser.parse_args()
    try:
        result = build_portal(args.packet, args.template, args.out)
        print("BLIND_REVIEW_PORTAL: " + json.dumps({
            "status": result["status"], "preview_count": result["mobile_previews_verified_on_disk"],
            "release": False,
        }))
        return 0
    except (PortalError, ValueError, OSError, KeyError) as exc:
        print("BLIND_REVIEW_PORTAL_UNVERIFIED: " + str(exc)[:200], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
