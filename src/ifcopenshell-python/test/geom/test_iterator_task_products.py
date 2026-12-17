# This file was generated with the assistance of an AI coding tool.


import pytest

import ifcopenshell
import ifcopenshell.geom


@pytest.mark.parametrize("num_threads", [1, 4])
def test_iterator_keeps_its_file_and_returns_task_products(num_threads):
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
#30=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#12));
#31=IFCPRODUCTDEFINITIONSHAPE($,$,(#30));
#32=IFCBUILDINGELEMENTPROXY('1kTvXnbbzCWw8lcMd1dR4o',$,'A',$,$,#9,#31,$,$);
#40=IFCEXTRUDEDAREASOLID(#10,#2,#11,2.);
#41=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#40));
#42=IFCPRODUCTDEFINITIONSHAPE($,$,(#41));
#43=IFCBUILDINGELEMENTPROXY('2kTvXnbbzCWw8lcMd1dR4o',$,'B',$,$,#9,#42,$,$);
ENDSEC;
END-ISO-10303-21;
"""
    )
    iterator = ifcopenshell.geom.iterator(ifcopenshell.geom.settings(), model, num_threads=num_threads)
    assert iterator.file is model
    assert iterator.initialize()
    products = [product for task in iterator.get_task_products() for product in task]
    assert sorted(product.Name for product in products) == ["A", "B"]
