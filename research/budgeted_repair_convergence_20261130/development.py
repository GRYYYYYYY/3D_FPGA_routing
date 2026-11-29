from common import *
from deadline import run
from routing import dev_context

def main():
    reg=read(HERE/'registration.json')
    def measured(tag,method,phase,weight=0):
        file=HERE/'receipts'/phase/tag/(method+'.json')
        if file.exists():
            r=read(file)
            assert r['termination_reason']!='execution_error'
            return r
        return run(dev_context(tag),tag,method,phase,weight)
    if sys.argv[1]=='online':
        for tag,c in read(HERE/'case_manifest.json').items():
            if c.get('cohort')!='confirmation' and c['root_verified']:measured(tag,'R','development')
        for tag in reg['controls']:measured(tag,'B','development')
    if sys.argv[1]=='calibrate':
        scores=[]
        for weight in reg['calibration']['cb_miss_weights']:
            rows=[measured(tag,'N1','calibration_'+str(weight),weight) for tag in reg['calibration']['cases']]
            scores.append(dict(weight=weight,accepted=sum(r['incumbent_available'] for r in rows),
                seconds=sum(r['total_elapsed_wall_s'] for r in rows)))
        write(HERE/'receipts/calibration.json',dict(scores=scores,selected=min(scores,key=lambda r:(-r['accepted'],r['seconds']))['weight']))

if __name__=='__main__':main()
