# STEP: DEFINE MATERIALS
{%- for i, (_, material) in enumerate(materials.items()) %}
{{ "mat" + "_%s" % i }} = DEFI_MATERIAU(
    ELAS = _F(
        E = {{ material.properties.YoungModulus }},
        NU = {{ material.properties.PoissonRatio }},
        RHO = {{ material.properties.MassDensity }}
    )
)
{% endfor %}
{%- if rigidLinkGroupNames %}
{%- set properties = (materials.values() | first).properties %}
# Keep the rigid arms' elastic stiffness without adding self-weight.
mat_rigid = DEFI_MATERIAU(
    ELAS = _F(
        E = {{ properties.YoungModulus }},
        NU = {{ properties.PoissonRatio }},
        RHO = 0.0
    )
)
{% endif %}
material = AFFE_MATERIAU(
    MAILLAGE = mesh,
    AFFE = (
        {%- for i, (_, material) in enumerate(materials.items()) %}
        _F(
            GROUP_MA = {{ material.groupNames }},
            MATER = {{ "mat" + "_%s" % i }},
        ),
        {%- endfor %}
        {%- if rigidLinkGroupNames %}
        _F(
            GROUP_MA = {{ rigidLinkGroupNames }},
            MATER = mat_rigid,
        ),
        {%- endif %}
    )
)
{{ "\n" }}
