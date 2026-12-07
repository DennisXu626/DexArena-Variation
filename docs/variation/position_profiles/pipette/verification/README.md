# Pipette transfer verification

The current tested revision is `7f42b000e122`. [Restore and transfer review](restore/README.md) · [Commands](restore/commands.json)

The published boundary campaign measured **336 accepted, 6 expected refusals and 0 mismatches in 342 requests**. Test code `f0bf13796f9bc4b5dd35dbd9509380ce65e68f16`. [Results, per-stage evidence and commands](final/README.md) · [Point ledger](final/points.csv) · [Boundary atlas](final/boundaries.pdf) · [Earlier campaign](previous-review.md)

## Joint requests by stage

The page's named-case filters show one input across applicable stages and profiles. Each refused reset records its typed cause and rollback. [Interactive lookup](../../../evidence/pipette_workspace/boundary-review/index.html#points) · [Inputs](../joint_requests.json)

| Joint fixture | Stage | Wide | Rectangular |
| --- | --- | --- | --- |
| nominal stations | AspirateLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Fwide%2Fjoint%2F-%2Fnominal%20stations) | — |
| insufficient cup to foot clearance | AspirateLiquid | [Refused · clearance:cup/rack](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Fwide%2Fjoint%2F-%2Finsufficient%20cup%20to%20foot%20clearance) | — |
| opposite workstation corners | AspirateLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Fwide%2Fjoint%2F-%2Fopposite%20workstation%20corners) | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Frectangular%2Fjoint%2F-%2Fopposite%20workstation%20corners) |
| northwest workstations | AspirateLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Fwide%2Fjoint%2F-%2Fnorthwest%20workstations) | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Frectangular%2Fjoint%2F-%2Fnorthwest%20workstations) |
| cup-rack 19.9 mm envelope | AspirateLiquid | [Refused · clearance:cup/rack](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Fwide%2Fjoint%2F-%2Fcup-rack%2019.9%20mm%20envelope) | [Refused · clearance:cup/rack](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Frectangular%2Fjoint%2F-%2Fcup-rack%2019.9%20mm%20envelope) |
| cup-rack 20.1 mm envelope | AspirateLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Fwide%2Fjoint%2F-%2Fcup-rack%2020.1%20mm%20envelope) | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=AspirateLiquid%2Frectangular%2Fjoint%2F-%2Fcup-rack%2020.1%20mm%20envelope) |
| nominal stations | DispenseLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Fwide%2Fjoint%2F-%2Fnominal%20stations) | — |
| insufficient cup to foot clearance | DispenseLiquid | [Refused · clearance:cup/rack](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Fwide%2Fjoint%2F-%2Finsufficient%20cup%20to%20foot%20clearance) | — |
| opposite workstation corners | DispenseLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Fwide%2Fjoint%2F-%2Fopposite%20workstation%20corners) | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Frectangular%2Fjoint%2F-%2Fopposite%20workstation%20corners) |
| northwest workstations | DispenseLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Fwide%2Fjoint%2F-%2Fnorthwest%20workstations) | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Frectangular%2Fjoint%2F-%2Fnorthwest%20workstations) |
| cup-rack 19.9 mm envelope | DispenseLiquid | [Refused · clearance:cup/rack](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Fwide%2Fjoint%2F-%2Fcup-rack%2019.9%20mm%20envelope) | [Refused · clearance:cup/rack](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Frectangular%2Fjoint%2F-%2Fcup-rack%2019.9%20mm%20envelope) |
| cup-rack 20.1 mm envelope | DispenseLiquid | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Fwide%2Fjoint%2F-%2Fcup-rack%2020.1%20mm%20envelope) | [Accepted](../../../evidence/pipette_workspace/boundary-review/index.html#sample=DispenseLiquid%2Frectangular%2Fjoint%2F-%2Fcup-rack%2020.1%20mm%20envelope) |

A dash marks an untested stage/profile combination for that fixture. Each link identifies the exact request for the named stage.

## Native actions and physical transfer

A direct transfer clips the tube collision wall to both guide slabs on the current frame. An upright offset of 2.35 mm fits. At 2.75 mm the wall extends 0.25 mm into the guide. The frozen replay checks every control frame. Northwest dispensing at seed 1917 stayed within the 20 µm contact allowance for 739/739 frames including reset. Strict zero-overlap was 23/739, with a maximum overlap of 7.32 µm. Reusing one scene for three aspiration attempts gave success, failure, success in native and both profiles. Earlier cross-seed aspiration was 5/8. [Current action table](final/README.md#native-actions-and-physical-transfer)
