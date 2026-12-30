# This file was generated with the assistance of an AI coding tool.


import pytest

import ifcopenshell
import ifcopenshell.geom


@pytest.mark.parametrize("num_threads", [1, 4])
def test_iterate_logs_to_the_given_logger(num_threads):
    # The proxy's grid placement is on two parallel axes, so its conversion logs
    # GEO062. iterate() must report it to the logger it was given.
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
#40=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#12));
#41=IFCPRODUCTDEFINITIONSHAPE($,$,(#40));
#42=IFCBUILDINGELEMENTPROXY('2kTvXnbbzCWw8lcMd1dR4o',$,'B_grid',$,$,#29,#41,$,$);
ENDSEC;
END-ISO-10303-21;
"""
    )
    logger = ifcopenshell.logger()
    logger.output_format(logger.FMT_INMEMORY)
    list(ifcopenshell.geom.iterate(ifcopenshell.geom.settings(), model, num_threads=num_threads, logger=logger))
    assert "GEO062" in map(lambda msg: msg.code, logger)
