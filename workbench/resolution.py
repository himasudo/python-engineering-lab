"""Finite-catalog teaching resolver using real packaging grammar and marker evaluation.

This intentionally exposes its policy/search; it is neither pip nor uv internals.
"""
from __future__ import annotations
from collections import defaultdict
import json
from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import parse_tag, sys_tags
from packaging.utils import canonicalize_name
from packaging.version import Version


def inspect_requirement(text,environment=None):
    if not isinstance(text,str) or len(text)>2000:raise ValueError('Requirement must be a string of at most 2000 characters')
    r=Requirement(text);env=default_environment();env.update(environment or {})
    return {'text':str(r),'name':r.name,'normalized_name':canonicalize_name(r.name),'specifier':str(r.specifier),'extras':sorted(r.extras),'url':r.url,'marker':str(r.marker) if r.marker else None,'active_for_base':r.marker.evaluate({**env,'extra':''}) if r.marker else True,'environment':env,'evidence':'Measured execution: packaging requirement/marker APIs'}


def solve(payload):
    raw=payload.get('candidates');roots_raw=payload.get('requirements');constraint_raw=payload.get('constraints',[])
    env=default_environment();supplied=payload.get('environment',{})
    if not isinstance(supplied,dict) or not all(isinstance(k,str) and isinstance(v,str) for k,v in supplied.items()):raise ValueError('environment must map names to strings')
    env.update(supplied)
    if not isinstance(raw,list) or len(raw)>150:raise ValueError('Provide at most 150 candidate records')
    if not isinstance(roots_raw,list) or not 0<len(roots_raw)<=30 or not all(isinstance(s,str) for s in roots_raw):raise ValueError('Provide 1–30 root requirement strings')
    if not isinstance(constraint_raw,list) or len(constraint_raw)>30 or not all(isinstance(s,str) for s in constraint_raw):raise ValueError('Constraints must be an array of at most 30 requirement strings')
    roots=[Requirement(x) for x in roots_raw];constraints=[Requirement(x) for x in constraint_raw]
    def no_url(r):
        if r.url:raise ValueError('Direct URL requirements are outside this finite-catalog model')
    for r in roots+constraints:no_url(r)
    catalog=defaultdict(list);unique=set()
    for c in raw:
        if not isinstance(c,dict):raise ValueError('Each candidate must be an object')
        name=canonicalize_name(c['name']);v=Version(c['version']);identity=(name,v)
        if identity in unique:raise ValueError('Duplicate name/version candidate')
        unique.add(identity)
        deps=c.get('requires_dist',[])
        if not isinstance(deps,list) or len(deps)>30 or not all(isinstance(x,str) for x in deps):raise ValueError('requires_dist must be at most 30 strings')
        parsed=[Requirement(x) for x in deps]
        for r in parsed:no_url(r)
        py=SpecifierSet(c.get('requires_python',''))
        tags=c.get('wheel_tags',['py3-none-any'])
        if not isinstance(tags,list) or not all(isinstance(x,str) for x in tags):raise ValueError('wheel_tags must be string tags')
        for t in tags:parse_tag(t)
        candidate={**c,'normalized_name':name,'parsed_version':v,'parsed_dependencies':parsed,'python_specifier':py}
        catalog[name].append(candidate)
    for values in catalog.values():values.sort(key=lambda c:c['parsed_version'],reverse=True)
    policy=payload.get('prereleases','stable-unless-requested')
    if policy not in ('stable-unless-requested','allow'):raise ValueError('prereleases must be stable-unless-requested or allow')
    supported=payload.get('supported_tags',['py3-none-any'])
    if not isinstance(supported,list) or len(supported)>1000 or not all(isinstance(s,str) for s in supported):raise ValueError('supported_tags must be a bounded array')
    target_tags=set()
    for t in supported:target_tags.update(parse_tag(t))
    max_states=3000;log=[];visits=0
    def event(action,reason,selected,**extra):
        log.append({'action':action,'reason':reason,'selected':{n:c['version'] for n,c in selected.items()},**extra})
    def active(req,extras=()):
        return req.marker is None or any(req.marker.evaluate({**env,'extra':x}) for x in ('',*sorted(extras)))
    def derive(selected):
        requirements={};edges=[];ignored=[];seen=set()
        def add(req,origin):
            key=(origin,str(req))
            if key in seen:return False
            seen.add(key);name=canonicalize_name(req.name)
            requirements.setdefault(name,[]).append((req,origin));edges.append({'from':origin,'to':name,'requirement':str(req)})
            return True
        for r in roots:
            if active(r):add(r,'<requested>')
            else:ignored.append({'from':'<requested>','requirement':str(r),'reason':'marker false'})
        for _ in range(200):
            changed=False
            for name,reqs in list(requirements.items()):
                c=selected.get(name)
                if not c:continue
                extras=set().union(*(r.extras for r,_ in reqs))
                for r in c['parsed_dependencies']:
                    if active(r,extras):changed=add(r,name+'=='+c['version']) or changed
            if not changed:break
        else:raise ValueError('Dependency edge propagation exceeded controlled limit')
        for c in constraints:
            name=canonicalize_name(c.name)
            if name in requirements and active(c):requirements[name].append((c,'<constraint>'))
        for name,reqs in requirements.items():
            candidate=selected.get(name)
            if candidate:
                extras=set().union(*(r.extras for r,_ in reqs))
                for r in candidate['parsed_dependencies']:
                    if not active(r,extras):ignored.append({'from':name+'=='+candidate['version'],'requirement':str(r),'reason':'marker false for active extras'})
        return requirements,edges,ignored
    def ineligible(c,reqs):
        if not c['python_specifier'].contains(env['python_full_version'],prereleases=True):return 'Requires-Python '+str(c['python_specifier'])+' excludes '+env['python_full_version']
        if not all(r.specifier.contains(c['parsed_version'],prereleases=True) for r,_ in reqs):return 'version outside accumulated constraints: '+' AND '.join(str(r.specifier) or '*' for r,_ in reqs)
        if c['parsed_version'].is_prerelease and policy!='allow' and not any(r.specifier.prereleases for r,_ in reqs):return 'prerelease candidate excluded by explicit model policy'
        wheel=set()
        for tag in c.get('wheel_tags',['py3-none-any']):wheel.update(parse_tag(tag))
        if not wheel&target_tags:return 'wheel tags do not intersect the supplied target-tag set'
        return None
    def search(selected):
        nonlocal visits
        visits+=1
        if visits>max_states:raise ValueError('Search limit reached; shrink the finite teaching catalog')
        reqs,edges,ignored=derive(selected)
        for name,c in selected.items():
            if name in reqs:
                reason=ineligible(c,reqs[name])
                if reason:event('reject selected',reason,selected,name=name);return None
        missing=next((n for n in reqs if n not in selected),None)
        if missing is None:
            event('satisfied','All active requirements and constraints satisfied',selected)
            return selected,reqs,edges,ignored
        for c in catalog.get(missing,[]):
            reason=ineligible(c,reqs[missing])
            if reason:event('skip candidate',reason,selected,name=missing,version=c['version']);continue
            chosen={**selected,missing:c};event('try candidate','Select '+missing+' '+c['version'],chosen)
            answer=search(chosen)
            if answer:return answer
            event('backtrack','Revoke '+missing+' '+c['version'],selected)
        event('exhausted','No eligible candidate remains for '+missing,selected)
        return None
    answer=search({})
    if answer:
        chosen,requirements,edges,ignored=answer
        selected={n:c['version'] for n,c in chosen.items()}
        active_requirements={n:[{'requirement':str(r),'origin':o} for r,o in reqs] for n,reqs in requirements.items()}
    else:selected=None;edges=[];ignored=[];active_requirements={}
    return {'selected':selected,'log':log,'visits':visits,'environment':env,'active_requirements':active_requirements,'edges':edges,'ignored_edges':ignored,'policy':{'order':'requirement insertion order; candidates descending PEP 440 version','prereleases':policy,'supported_tags':supported},'evidence':'Simplified finite-catalog search using measured packaging Version/Requirement/SpecifierSet/Marker/tag operations','limitations':['Not pip or uv: no index requests, source builds, installed-state preferences, yanks, network costs or production resolver heuristics.','Target tags are supplied explicitly; default py3-none-any covers the included pure-Python fixtures only.','Markers are evaluated with supplied overrides merged into the app server default environment.','Prerelease eligibility is an explicit teaching policy, not a claim to reproduce every pip policy.']}
