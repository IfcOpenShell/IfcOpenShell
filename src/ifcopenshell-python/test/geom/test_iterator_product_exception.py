# This file was generated with the assistance of an AI coding tool.


import pytest

import ifcopenshell
import ifcopenshell.geom


@pytest.mark.parametrize("num_threads", [1, 4])
@pytest.mark.parametrize("no_parallel_mapping", [False, True])
def test_iterator_continues_after_product_exception_10386(num_threads, no_parallel_mapping):
    # https://github.com/IfcOpenShell/IfcOpenShell/issues/10386
    # Each proxy has its own representation. B_grid's placement, on two parallel
    # axes, cannot be converted; the iterator must still return the later products C and D.
    model = ifcopenshell.file.from_string(
        """ISO-10303-21;
HEADER;
FILE_DESCRIPTION((''),'2;1');
FILE_NAME('','',(''),(''),'','','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCCARTESIANPOINT((0.,0.,0.));
#2=IFCAXIS2PLACEMENT3D(#1,$,$);
#3=IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,#2,$);
#4=IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,#3,$,.MODEL_VIEW.,$);
#5=IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);
#7=IFCUNITASSIGNMENT((#5));
#8=IFCPROJECT('0YvctVUKr0kugbFTf53O9L',$,'P',$,$,$,$,(#3),#7);
#9=IFCLOCALPLACEMENT($,#2);
#10=IFCRECTANGLEPROFILEDEF(.AREA.,$,$,1.,1.);
#11=IFCDIRECTION((0.,0.,1.));
#12=IFCEXTRUDEDAREASOLID(#10,#2,#11,1.);
#20=IFCCARTESIANPOINT((0.,0.));
#21=IFCCARTESIANPOINT((10.,0.));
#22=IFCCARTESIANPOINT((0.,5.));
#19=IFCCARTESIANPOINT((10.,5.));
#23=IFCPOLYLINE((#20,#21));
#24=IFCPOLYLINE((#22,#19));
#25=IFCGRIDAXIS('A',#23,.T.);
#26=IFCGRIDAXIS('1',#24,.T.);
#27=IFCGRID('0aTvXnbbzCWw8lcMd1dR4o',$,'G',$,$,#9,$,(#25),(#26),$,.RECTANGULAR.);
#28=IFCVIRTUALGRIDINTERSECTION((#25,#26),(0.,0.,0.));
#29=IFCGRIDPLACEMENT(#28,$);
#30=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#12));
#31=IFCPRODUCTDEFINITIONSHAPE($,$,(#30));
#32=IFCBUILDINGELEMENTPROXY('1kTvXnbbzCWw8lcMd1dR4o',$,'A',$,$,#9,#31,$,$);
#40=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#12));
#41=IFCPRODUCTDEFINITIONSHAPE($,$,(#40));
#42=IFCBUILDINGELEMENTPROXY('2kTvXnbbzCWw8lcMd1dR4o',$,'B_grid',$,$,#29,#41,$,$);
#50=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#12));
#51=IFCPRODUCTDEFINITIONSHAPE($,$,(#50));
#52=IFCBUILDINGELEMENTPROXY('3kTvXnbbzCWw8lcMd1dR4o',$,'C',$,$,#9,#51,$,$);
#60=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#12));
#61=IFCPRODUCTDEFINITIONSHAPE($,$,(#60));
#62=IFCBUILDINGELEMENTPROXY('0kTvXnbbzCWw8lcMd1dR4o',$,'D',$,$,#9,#61,$,$);
ENDSEC;
END-ISO-10303-21;
"""
    )
    settings = ifcopenshell.geom.settings()
    settings.set("no-parallel-mapping", no_parallel_mapping)
    logger = ifcopenshell.logger()
    logger.output_format(logger.FMT_INMEMORY)
    iterator = ifcopenshell.geom.iterator(settings, model, num_threads=num_threads, logger=logger)
    names = []
    assert iterator.initialize()
    while True:
        names.append(model[iterator.get().id].Name)
        if not iterator.next():
            break

    # B_grid is emitted but logs an error on missing placement
    # GEO062: Converting product with identity matrix: {prod}
    assert sorted(names) == ["A", "B_grid", "C", "D"]
    assert "GEO062" in map(lambda msg: msg.code, logger)
