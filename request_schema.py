"""Generate the JSON Schema used to describe the experiment tool to agents."""
from adapter import BOUNDS as ENGINE_LIMITS


def schema(cat):
    def obj(properties, required=()):
        return dict(type='object', additionalProperties=False, properties=properties,
                    required=list(required))

    def num(pair, integral=True):
        return dict(type='integer' if integral else 'number', minimum=pair[0], maximum=pair[1])

    def roster(engine=False):
        member = dict(id=dict(enum=[u['id'] for u in cat['units']]),level=num((1,50000)),
                      x=num((234,394),False),y=num((174,244),False),
                      marks=dict(type='object',propertyNames=dict(enum=sorted(cat['marks'])),
                                 maxProperties=5,additionalProperties=num((1,5))))
        if engine:
            member['aw']=dict(type='array',items=dict(type='string'),
                              minItems=3,maxItems=3,uniqueItems=True)
        return dict(oneOf=[dict(enum=sorted(cat['presets'])),
                    dict(type='array',minItems=1,maxItems=8,items=obj(member,['id']))])

    limits = {k:num(v, k in ('seed','count','limit','enemies')) for k,v in cat['bounds'].items()}
    squad = obj(dict(limits,mode=dict(enum=sorted(cat['scenarios'])),
                     a={'$ref':'#/$defs/team'},b={'$ref':'#/$defs/team'}))
    ice = obj(dict(wave=dict(enum=cat['models']['ice']['waves']),seed=limits['seed'],
                   count=num((1,40)),limit=num((1,1200)),proximity=num((0,1),False),
                   exposure_budget=dict(anyOf=[num((0.01,1200),False),dict(type='null')]),
                   build=obj({key:num((0,8)) for key in cat['models']['ice']['build']})))
    measured = obj(dict(seeds=dict(type='array',minItems=1,maxItems=3,uniqueItems=True,
                                   items=dict(enum=[53,54,55]))))
    waves = obj(dict(wave=dict(enum=[93,995,999,1001]),window=dict(enum=[450,1200,'longest'])))
    common = {k:num(v) for k,v in ENGINE_LIMITS.items() if k!='wave'}
    common['rng']=dict(enum=['native','compat'])
    offset=obj(dict(seat=num((1,16)),x=num((234,394),False),y=num((174,244),False)),['seat','x','y'])
    engine=dict(oneOf=[obj(dict(common,saved=dict(const=False),team=roster(True),wave=num(ENGINE_LIMITS['wave']))),
                       obj(dict(common,saved=dict(const=True),positions=dict(type='array',items=offset,maxItems=16)),['saved'])])
    bodies = []
    for name,cfg in dict(squad=squad,ice=ice,measured=measured,waves=waves,engine=engine).items():
        bodies.append(obj(dict(id=dict(type=['string','integer','null']),protocol=dict(const=1),
                        detail=dict(enum=['summary','rows','trace']),model=dict(const=name),
                        config=cfg), [] if name=='squad' else ['model']))
    return {'$schema':'https://json-schema.org/draft/2020-12/schema', '$defs':{'team':roster()},
            'title':'Slotbound experiment request v1','oneOf':bodies,
            'description':'The runner also validates seat capacity, compatible awakenings, boss count, shared final slots and backend availability.'}
