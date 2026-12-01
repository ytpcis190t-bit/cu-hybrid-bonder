"""STEP 파일의 부품별 이름 · 바운딩 박스 · 부피 · 면 수를 출력"""
import sys
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE

def parts(path):
    doc = TDocStd_Document(TCollection_ExtendedString("doc"))
    r = STEPCAFControl_Reader(); r.SetNameMode(True)
    r.ReadFile(path); r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    labs = TDF_LabelSequence(); st.GetShapes(labs)
    out = []
    for i in range(1, labs.Length() + 1):
        L = labs.Value(i)
        if st.IsAssembly_s(L): continue
        nm = TDataStd_Name()
        name = nm.Get().ToExtString() if L.FindAttribute(TDataStd_Name.GetID_s(), nm) else "?"
        shp = st.GetShape_s(L)
        b = Bnd_Box(); BRepBndLib.Add_s(shp, b); b.SetGap(0)
        g = GProp_GProps(); BRepGProp.VolumeProperties_s(shp, g)
        nf = 0; e = TopExp_Explorer(shp, TopAbs_FACE)
        while e.More(): nf += 1; e.Next()
        out.append((name, [round(v, 2) for v in b.Get()], round(g.Mass(), 1), nf))
    return out

if __name__ == "__main__":
    for p in parts(sys.argv[1]): print(p)
