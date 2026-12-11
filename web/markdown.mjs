/* Small offline renderer for the app's authored Markdown subset. No raw HTML. */
export const escapeHTML=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const slug=s=>s.replace(/`/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
function safeLink(url,base){
 if(/^https?:\/\//.test(url))return url;
 if(url.startsWith('#')){
  if(/^#(?:read|depth|workbench|experiments|resolution|walks|state|execution|imports|toml|resolve|wheels|sources|failures|evidence)(?:\/|$)/.test(url))return url;
  return base?base+'/'+url.slice(1):url;
 }
 if(!url.startsWith('/')&&!url.includes('..')&&!/^[A-Za-z]+:/.test(url))return '/files/'+url;
 if(url.startsWith('/files/'))return url;
 return null;
}
export function inlineMarkdown(text,base=''){
 const pattern=/(`+)([^`]*?)\1|\[([^\]]+)\]\(([^\s)]+)\)|\*\*([^*]+)\*\*|\*([^*\n]+)\*/g;
 let out='',last=0;
 for(const m of text.matchAll(pattern)){
  out+=escapeHTML(text.slice(last,m.index));
  if(m[1])out+='<code>'+escapeHTML(m[2])+'</code>';
  else if(m[3]){
   const url=safeLink(m[4],base);out+=url?`<a href="${escapeHTML(url)}" ${url.startsWith('http')?'target="_blank" rel="noopener noreferrer"':''}>${escapeHTML(m[3])}</a>`:escapeHTML(m[3])+' ('+escapeHTML(m[4])+')';
  }else if(m[5])out+='<strong>'+escapeHTML(m[5])+'</strong>';
  else out+='<em>'+escapeHTML(m[6])+'</em>';
  last=m.index+m[0].length;
 }
 return out+escapeHTML(text.slice(last));
}
function cells(line){
 const list=[];let current='',code=false,escape=false;
 for(const c of line.trim()){
  if(escape){current+=c;escape=false;continue;}
  if(c==='\\'){escape=true;continue;}
  if(c==='`')code=!code;
  if(c==='|'&&!code){list.push(current.trim());current='';}else current+=c;
 }
 list.push(current.trim());if(list[0]==='')list.shift();if(list.at(-1)==='')list.pop();return list;
}
export function codeBlock(s,lang=''){
 const highlighted=escapeHTML(s).replace(/(&quot;.*?&quot;|&#39;.*?&#39;|\b(?:def|return|import|from|class|with|as|if|else|for|in|while|try|except|finally|raise|const|let|function|None|True|False|NULL|static|struct|int|void)\b|#[^\n]*)/g,m=>`<span class="${m.startsWith('#')?'tok-comment':m.startsWith('&')?'tok-string':'tok-key'}">${m}</span>`);
 return `<div class="code-wrap"><button class="copy" data-copy aria-label="Copy code">Copy</button><pre><code class="language-${escapeHTML(lang)}">${highlighted}</code></pre></div>`;
}
export function renderMarkdown(text,{base='',headingOffset=0}={}){
 const lines=text.replace(/\r/g,'').split('\n');let html='',i=0;const headings=[],used=new Map();
 const paragraph=[];const flush=()=>{if(paragraph.length){html+='<p>'+inlineMarkdown(paragraph.join(' '),base)+'</p>';paragraph.length=0;}};
 while(i<lines.length){
  const line=lines[i];let m;
  if((m=line.match(/^\s*(```+|~~~+)([\w+-]*)\s*$/))){flush();const marker=m[1],lang=m[2];let code=[];i++;while(i<lines.length&&!lines[i].trim().startsWith(marker)){code.push(lines[i++]);}i++;html+=codeBlock(code.join('\n'),lang);continue;}
  if((m=line.match(/^(#{1,6})\s+(.+)$/))){flush();const level=Math.max(1,Math.min(6,m[1].length+headingOffset));let id=slug(m[2]);const n=used.get(id)||0;used.set(id,n+1);if(n)id+='-'+n;headings.push({level,id,title:m[2].replace(/`/g,'')});html+=`<h${level} id="${id}">${inlineMarkdown(m[2],base)}</h${level}>`;i++;continue;}
  if(i+1<lines.length&&line.includes('|')&&/^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(lines[i+1])){
   flush();const heads=cells(line);let rows=[];i+=2;while(i<lines.length&&lines[i].trim()&&lines[i].includes('|'))rows.push(cells(lines[i++]));
   html+='<div class="wide-scroll"><table><thead><tr>'+heads.map(x=>'<th scope="col">'+inlineMarkdown(x,base)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+heads.map((_,j)=>'<td>'+inlineMarkdown(row[j]||'',base)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';continue;
  }
  if(/^\s*(?:[-*+] |\d+[.)] )/.test(line)){
   flush();const ordered=/^\s*\d+[.)]/.test(line),tag=ordered?'ol':'ul';let items=[];
   while(i<lines.length&&/^\s*(?:[-*+] |\d+[.)] )/.test(lines[i]))items.push(lines[i++].replace(/^\s*(?:[-*+] |\d+[.)] )/,''));
   html+='<'+tag+'>'+items.map(x=>'<li>'+inlineMarkdown(x,base)+'</li>').join('')+'</'+tag+'>';continue;
  }
  if(/^>\s?/.test(line)){flush();let q=[];while(i<lines.length&&/^>\s?/.test(lines[i]))q.push(lines[i++].replace(/^>\s?/,''));html+='<blockquote>'+renderMarkdown(q.join('\n'),{base}).html+'</blockquote>';continue;}
  if(/^\s*(?:---+|\*\*\*+)\s*$/.test(line)){flush();html+='<hr>';i++;continue;}
  if(!line.trim()){flush();i++;continue;}
  paragraph.push(line.trim());i++;
 }
 flush();return {html,headings};
}
