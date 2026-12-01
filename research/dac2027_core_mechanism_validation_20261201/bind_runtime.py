"""Register the current library bytes without editing historical runners or inputs."""
import datetime
import re
import subprocess
from study import *

def main():
    pkg=DEV/'supply_native_mask'
    legacy=DATA/'results/architecture_flow_20261027/serial_strict_reexecution_20261103/runtime_dependency_binding.json'
    binding=read(legacy)
    differences={}
    for name,expected in list(binding['sha256'].items()):
        h=sha(name)
        if h!=expected:
            differences[name]=dict(v1=expected,v2=h)
            binding['sha256'][name]=h
    binary=pkg/'build/bin/vpr'
    output=subprocess.check_output(['ldd',binary],text=True)
    assert 'not found' not in output
    for path in re.findall(r'(/[^\s()]+)',output):
        path=Path(path).resolve()
        binding['sha256'][str(path)]=sha(path)
    binding['sha256'][str(binary)]=sha(binary)
    target=ROOT/'runtime_v2'
    target.mkdir(exist_ok=True)
    source=pkg/'src/run_serial_seed_resource_state_analysis_stream_v1.py'
    src=source.read_text()
    token="shutil.copy2(OLD / 'runtime_dependency_binding.json',"
    assert src.count(token)==1
    out=ROOT/'local/native_adapter/src'/source.name
    out.parent.mkdir(parents=True,exist_ok=True)
    adapted=src.replace(token,"shutil.copy2(Path(os.environ['CORE_RUNTIME_BINDING']),")
    out.write_text(adapted)
    link=out.parents[1]/'build'
    if not link.exists():link.symlink_to(pkg/'build',target_is_directory=True)
    file=target/'binding.json'
    if file.exists():assert binding==read(file)
    else:write(file,binding)
    failed=[]
    for path in sorted((ROOT/'local/failed_v1/B').glob('*/*/measured.json')):
        f=path.parent
        log=f/'native_0/native.log'
        assert 'Input hash mismatch' in log.read_text() and not list(f.glob('native_0/native/runs/state/manifest.json'))
        failed.append(dict(case=f.parent.name,arm=f.name,native_launches=0,**read(path),log=str(log),sha256=sha(log)))
    for exp in ('experiment1','experiment2'):
        file2=ROOT/exp/'registration_v2.json'
        record=dict(parent=sha(ROOT/exp/'registration.json'),applies='fresh native prefix only; mode A results retain v1',
            original_runner=sha(source),adapter=sha(out),native_binary=sha(binary),ldd=output,
            binding=sha(file),legacy_manifest=sha(legacy),drift=differences,failed_v1=failed if exp=='experiment1' else [],
            rule='Replace sole runtime manifest source in private launcher; verify full registered digests; native binary, input IDs, archived route SHA and all scientific rules pinned.')
        if file2.exists():
            old=read(file2)
            assert old['binding']==sha(file) and old['adapter']==sha(out)
        else:
            write(file2,dict(record,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
if __name__=='__main__':main()
