# FLImagingClrPy 선언 # Declare FLImagingClrPy
from FLImagingClrPy import *
import FLImagingCLR.ThreeDim.SpacePlanning as SP

# You must call the following function once
# before using any features of the FLImaging(R) library
CLibraryUtilities.Initialize()

# Error 출력 함수 import # Import Error Output Function
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "Common"))

from ErrorPrint import *

# SpacePlanningStaticSP 고급 예제: top item 만 한 개씩 반대편 팔레트로 옮긴 뒤 다시 되돌립니다.
# Advanced SpacePlanningStaticSP example: move only top-pickable items to the other pallet and back.
# 모든 품목은 수평 회전을 허용하며, world Z축이 위를 향합니다.
# All items allow horizontal rotation; the world Z axis points upward.
# 상단 물품 집기 판정은 그리퍼의 수평 영역이 아이템 안에 들어오는 이 예제의 설정을 전제로 합니다.
# The top-item picking check assumes the gripper footprint stays inside each item, as configured here.


# 배치된 물품 하나. flpMin/flpMax 는 회전 적용 후 영역 # Placed item; flpMin/flpMax store rotated bounds
class SItemInstance:
	def __init__(self):
		self.i32ItemSpecIndex = 0
		self.placement = None
		self.flpMin = None
		self.flpMax = None


# 이 예제의 팔레트는 world 축과 나란합니다. # The example pallets are aligned with the world axes.
def MakeItemInstance(listItemSpecs, placement):
	itemSpec = listItemSpecs[placement.i32ItemIndex]
	bRotated = placement.eRotation in (SP.EItemRotation.CounterClockwise90, SP.EItemRotation.Clockwise90)
	f32Width = itemSpec.f32Depth if bRotated else itemSpec.f32Width
	f32Depth = itemSpec.f32Width if bRotated else itemSpec.f32Depth
	f32OffsetX = itemSpec.f32PivotOffsetX
	f32OffsetY = itemSpec.f32PivotOffsetY

	if placement.eRotation == SP.EItemRotation.CounterClockwise90:
		f32OffsetX = -itemSpec.f32PivotOffsetY
		f32OffsetY = itemSpec.f32PivotOffsetX
	elif placement.eRotation == SP.EItemRotation.CounterClockwise180:
		f32OffsetX = -itemSpec.f32PivotOffsetX
		f32OffsetY = -itemSpec.f32PivotOffsetY
	elif placement.eRotation == SP.EItemRotation.Clockwise90:
		f32OffsetX = itemSpec.f32PivotOffsetY
		f32OffsetY = -itemSpec.f32PivotOffsetX

	instance = SItemInstance()
	instance.i32ItemSpecIndex = placement.i32ItemIndex
	instance.placement = placement
	instance.flpMin = CFLPoint3[Single](placement.flpPosition.x - f32OffsetX - f32Width / 2,
		placement.flpPosition.y - f32OffsetY - f32Depth / 2, placement.flpPosition.z - itemSpec.f32Height)
	instance.flpMax = CFLPoint3[Single](instance.flpMin.x + f32Width,
		instance.flpMin.y + f32Depth, placement.flpPosition.z)
	return instance


# lower 위에 upper 가 얹혀 있는지 판정 # Check whether upper rests on lower
def IsBelow(lower, upper):
	bXOverlap = (lower.flpMin.x < upper.flpMax.x) and (upper.flpMin.x < lower.flpMax.x)
	bYOverlap = (lower.flpMin.y < upper.flpMax.y) and (upper.flpMin.y < lower.flpMax.y)
	bUpperIsAbove = upper.flpMin.z >= lower.flpMax.z - 0.001

	return bXOverlap and bYOverlap and bUpperIsAbove


# 한 팔레트의 배치 상태와 상단 물품 판정용 listCountAbove # Pallet placement state and listCountAbove for top-item checks
class SPalletState:
	def __init__(self):
		self.listItems = []
		self.listCountAbove = []

	def Clear(self):
		self.listItems = []
		self.listCountAbove = []

	# 물품을 추가하고 아래 물품들의 count 갱신 # Add an item and update count of items below it
	def AddInstance(self, instance):
		for i in range(len(self.listItems)):
			if IsBelow(self.listItems[i], instance):
				self.listCountAbove[i] += 1

		self.listItems.append(instance)
		self.listCountAbove.append(0)

	# 지정 타입의 상단 물품을 제거하고 새로 드러난 상단 인덱스를 반환 # Remove one top item and return newly exposed tops
	def RemovePickableOfType(self, i32ItemSpecIndex, listNewlyPickable):
		i32Found = -1
		for j in range(len(self.listItems)):
			if self.listItems[j].i32ItemSpecIndex == i32ItemSpecIndex and self.listCountAbove[j] == 0:
				i32Found = j
				break

		if i32Found < 0:
			return CResult(EResult.DoesNotExist)

		removed = self.listItems[i32Found]
		del self.listItems[i32Found]
		del self.listCountAbove[i32Found]

		for i in range(len(self.listItems)):
			if IsBelow(self.listItems[i], removed):
				i32Old = self.listCountAbove[i]
				self.listCountAbove[i] -= 1

				if i32Old == 1:
					listNewlyPickable.append(i)

		return CResult(EResult.OK)


# 캐시가 기준 파일보다 최신인지 확인 # Check whether the cache is newer than the reference file
def IsCacheUpToDate(strCache, strReference):
	if not os.path.exists(strCache):
		return False

	if not os.path.exists(strReference):
		return False

	return os.path.getmtime(strCache) > os.path.getmtime(strReference)


# 동일 사양으로 알고리즘 구성 및 학습 # Configure and learn with identical specs
def ConfigureAndLearn(spacePlanningStaticSP, flpPalletSize, f32WorldXOffset, listItemSpecs, listItemCounts):
	res = CResult(EResult.UnknownError)

	while True:
		# 재학습 시 사양 중복 추가 방지 # Avoid duplicated specs on re-learn
		spacePlanningStaticSP.Clear()

		if (res := spacePlanningStaticSP.SetCalibrationPoint(SP.ECalibrationCorner.LeftNear, CFLPoint3[Single](f32WorldXOffset, 0, 0))).IsFail() or \
		   (res := spacePlanningStaticSP.SetCalibrationPoint(SP.ECalibrationCorner.RightNear, CFLPoint3[Single](f32WorldXOffset + flpPalletSize.x, 0, 0))).IsFail() or \
		   (res := spacePlanningStaticSP.SetCalibrationPoint(SP.ECalibrationCorner.RightFar, CFLPoint3[Single](f32WorldXOffset + flpPalletSize.x, flpPalletSize.y, 0))).IsFail() or \
		   (res := spacePlanningStaticSP.SetPalletHeight(flpPalletSize.z)).IsFail():
			break

		# 중앙 흡착 그리퍼: 폭·깊이·높이 1.5, 1.5, 1.0, pivot 위 밑면 간격 0.5.
		# Centered suction gripper: width/depth/height 1.5, 1.5, 1.0; bottom offset 0.5 above the pivot.
		# 팔레트·아이템과 같은 단위이며 실제 그리퍼 치수에 맞춰 설정합니다.
		# Use the same units as the pallet/items and adjust these values to the actual gripper.
		if (res := spacePlanningStaticSP.SetApproachClearanceBox(1.5, 1.5, 1.0, 0.5)).IsFail():
			break

		bFailed = False
		for itemSpec in listItemSpecs:
			if (res := spacePlanningStaticSP.AddItemSpec(itemSpec)).IsFail():
				bFailed = True
				break

		if bFailed:
			break

		itemCounts = List[Int32]()
		for i32Count in listItemCounts:
			itemCounts.Add(i32Count)

		parameters = SP.SStaticListParameters(itemCounts)
		if (res := spacePlanningStaticSP.SetStaticListParameters(parameters)).IsFail() or \
		   (res := spacePlanningStaticSP.EnableImmediateScoreEvaluation(False)).IsFail():
			break

		if (res := spacePlanningStaticSP.Learn()).IsFail() or \
		   (res := spacePlanningStaticSP.SetExecutionMode(SP.EExecutionMode.EvaluateScore)).IsFail() or \
		   (res := spacePlanningStaticSP.Execute()).IsFail():
			break

		if not spacePlanningStaticSP.HasValidOptimalStrategy():
			res = CResult(EResult.NoResult)
		break

	return res


# 캐시가 유효하면 Load, 아니면 Learn 후 Save # Load a valid cache, otherwise learn and save
def LearnOrLoadModel(spacePlanningStaticSP, strCache, strSource, flpPalletSize, f32WorldXOffset, listItemSpecs, listItemCounts):
	res = CResult(EResult.UnknownError)

	# 캐시가 소스보다 최신이면 학습 결과를 불러옴 # Load the learned result from a newer cache
	if IsCacheUpToDate(strCache, strSource):
		res = spacePlanningStaticSP.Load(strCache)

		# PartialOK 는 파라미터만 로드된 상태이므로 재학습 필요 # PartialOK means parameters were loaded but learning is required
		if res.IsOK() and spacePlanningStaticSP.IsLearned() and spacePlanningStaticSP.HasValidOptimalStrategy():
			print(f"Loaded cached model: {strCache}")
			return res

	# ConfigureAndLearn 이 Clear 하므로 부분 로드 상태여도 안전 # ConfigureAndLearn clears any partial-load state
	if (res := ConfigureAndLearn(spacePlanningStaticSP, flpPalletSize, f32WorldXOffset, listItemSpecs, listItemCounts)).IsFail():
		return res

	# 저장 실패는 예제 진행에 치명적이지 않으므로 경고만 출력 # Save failure is non-fatal for this example
	resSave = spacePlanningStaticSP.Save(strCache)
	if resSave.IsFail():
		print(f"Warning: failed to cache model ({strCache}): {resSave.GetString()}")
	else:
		print(f"Learned and cached model: {strCache}")

	return res


# 수동으로 관리하는 배치를 재생하여 world 객체 생성 # Replay manually tracked placements as world objects
def BuildPalletObjects(source, pallet):
	replay = CSpacePlanningStaticSP()
	try:
		res = replay.Assign(source)
		if res.IsFail():
			return res, None
		if (res := replay.ClearInteractiveStates()).IsFail() or \
		   (res := replay.SetExecutionMode(SP.EExecutionMode.Interactive)).IsFail() or \
		   (res := replay.SelectStrategy(SP.SSpacePlanningStrategyId(SP.EStrategyGroup.Online, 0))).IsFail() or \
		   (res := replay.Execute()).IsFail():
			return res, None

		for item in pallet.listItems:
			if (res := replay.PushItem(item.placement.i32ItemIndex, 1)).IsFail() or \
			   (res := replay.AddPlacement(item.placement)).IsFail():
				return res, None
		return replay.Get3DObject(CFL3DObjectGroup())
	finally:
		replay.Dispose()


# 팔레트와 배치된 품목을 뷰에 그리기 # Draw the pallet and placed items into the view
def PushPalletToView(view3D, source, pallet):
	res, flog = BuildPalletObjects(source, pallet)
	if res.IsFail():
		return res
	i32PalletIndex = source.GetItemSpecCount()
	for i in range(i32PalletIndex, flog.GetObjectCount()):
		res, i32ObjIndex = view3D.PushObject(flog.GetObjectByIndex(i), -1)
		if res.IsFail():
			return res
		obj = view3D.GetView3DObject(i32ObjIndex)
		if obj is not None:
			obj.SetOpacity(0.15 if i == i32PalletIndex else 0.6)
	return res


# source 의 상단 물품을 dstAlg 추천 위치로 모두 이송 # Move all top-pickable source items to destination recommendations
def TransferAllItems(srcPallet, dstAlg, dstPallet, listItemSpecs, strLabel, fnOnStep):
	res = CResult(EResult.UnknownError)

	if (res := dstAlg.ClearInteractiveStates()).IsFail():
		return res

	if (res := dstAlg.SetExecutionMode(SP.EExecutionMode.Interactive)).IsFail() or \
	   (res := dstAlg.Execute()).IsFail():
		return res

	# 현재 상단 물품을 목적지 대기열에 추가 # Push currently top-pickable items into the destination queue
	for i in range(len(srcPallet.listItems)):
		if srcPallet.listCountAbove[i] != 0:
			continue

		if (res := dstAlg.PushItem(srcPallet.listItems[i].i32ItemSpecIndex, 1)).IsFail():
			return res

	i32Step = 0
	while len(srcPallet.listItems) > 0:
		# 목적지 추천 물품/위치 조회 # Get the next destination recommendation
		placement = SP.SPlacementInfo()
		res, placement = dstAlg.GetRecommendedNextPlacement(placement)
		if res.IsFail():
			break

		# 목적지에 추천 위치 그대로 배치 # Place into the destination at the recommended position
		if (res := dstAlg.AddPlacement(placement)).IsFail():
			return res

		dstPallet.AddInstance(MakeItemInstance(listItemSpecs, placement))

		# 같은 타입의 상단 물품 제거 # Remove a top item of the recommended type
		listNewlyPickable = []
		if (res := srcPallet.RemovePickableOfType(placement.i32ItemIndex, listNewlyPickable)).IsFail():
			return res

		bFailed = False
		for i32Idx in listNewlyPickable:
			if (res := dstAlg.PushItem(srcPallet.listItems[i32Idx].i32ItemSpecIndex, 1)).IsFail():
				bFailed = True
				break

		if bFailed:
			break

		i32Step += 1
		print(
			f"[{strLabel}] step {i32Step:2d}: picked item type {placement.i32ItemIndex} "
			f"-> placed at world "
			f"[{placement.flpPosition.x:.1f}, {placement.flpPosition.y:.1f}, {placement.flpPosition.z:.1f}]  "
			f"(source left: {len(srcPallet.listItems)})"
		)

		if fnOnStep is not None:
			if (res := fnOnStep()).IsFail():
				return res

	return res


# 메인 함수 # Main function
def main():
	# 3D 뷰 선언 # Declare 3D view
	view3DResult = CGUIView3D()

	res = CResult(EResult.UnknownError)

	while True:
		# 물품 사양과 개수 설정 # Set item specs and counts
		listItemSpecs = [
			SP.SItemSpec(3.0, 4.0, 3.0),
			SP.SItemSpec(2.0, 5.9, 4.3),
			SP.SItemSpec(4.0, 3.5, 3.0),
			SP.SItemSpec(5.0, 2.5, 3.0)
		]
		listItemCounts = [4, 3, 3, 3]

		flpPalletSizeA = CFLPoint3[Single](9.0, 10.0, 12.0)
		flpPalletSizeB = CFLPoint3[Single](10.0, 9.0, 11.0)

		# A/B 팔레트를 서로 다른 사양으로 학습 # Learn pallets A/B with different specs
		spacePlanningStaticSPA = CSpacePlanningStaticSP()
		spacePlanningStaticSPB = CSpacePlanningStaticSP()

		# 모델 캐시 파일 설정 # Set model cache files
		strSource = os.path.abspath(__file__)
		strCacheA = f"SpacePlanningStaticRoundTrip_A.{spacePlanningStaticSPA.GetFileExtension()}"
		strCacheB = f"SpacePlanningStaticRoundTrip_B.{spacePlanningStaticSPB.GetFileExtension()}"

		if (res := LearnOrLoadModel(spacePlanningStaticSPA, strCacheA, strSource, flpPalletSizeA, 0.0, listItemSpecs, listItemCounts)).IsFail():
			ErrorPrint(res, "Failed to prepare model for pallet A.")
			break

		if (res := LearnOrLoadModel(spacePlanningStaticSPB, strCacheB, strSource, flpPalletSizeB, 18.0, listItemSpecs, listItemCounts)).IsFail():
			ErrorPrint(res, "Failed to prepare model for pallet B.")
			break

		# 학습 결과로 A 의 초기 적재 상태 구성 # Build initial pallet A state from learned placements
		palletA = SPalletState()
		palletB = SPalletState()

		listLearnedA = List[SP.SPlacementInfo]()
		res, listLearnedA = spacePlanningStaticSPA.GetLearnedPlacements(listLearnedA)
		if res.IsFail():
			ErrorPrint(res, "Failed to get learned placements for pallet A.")
			break

		for i in range(listLearnedA.Count):
			p = listLearnedA[i]
			palletA.AddInstance(MakeItemInstance(listItemSpecs, p))

		# 3D 뷰 생성 # Create 3D view
		if (res := view3DResult.Create(600, 0, 1300, 650)).IsFail():
			ErrorPrint(res, "Failed to create the 3D view.")
			break

		view3DResult.SetRenderingTransparencyMode(ERenderingTransparencyMode.DepthPeelingOIT)
		view3DResult.SetRenderingResolutionScale(2)

		view3DResult.GetLayer(0).DrawTextCanvas(CFLPoint[Double](0, 0), "Static SP Round Trip - pick top items only", EColor.YELLOW, EColor.BLACK, 20)

		bZoomFitted = False

		# 매 스텝 두 팔레트 다시 그리기 # Redraw both pallets on each step
		def fnRender():
			nonlocal bZoomFitted

			if not view3DResult.IsAvailable():
				return CResult(EResult.NoResult)

			view3DResult.Lock()
			view3DResult.ClearObjects()

			resRender = PushPalletToView(view3DResult, spacePlanningStaticSPA, palletA)
			if resRender.IsOK():
				resRender = PushPalletToView(view3DResult, spacePlanningStaticSPB, palletB)

			if not bZoomFitted:
				view3DResult.ZoomFit()
				bZoomFitted = True

			view3DResult.Unlock()
			view3DResult.Invalidate(True)

			CThreadUtilities.Sleep(500)
			return resRender

		# 초기 상태 표시 # Show the initial state
		if (res := fnRender()).IsFail():
			ErrorPrint(res, "Failed to render pallets.")
			break

		# A -> B 이송 # Transfer A -> B
		print("Starting transfer A->B.")
		if (res := TransferAllItems(palletA, spacePlanningStaticSPB, palletB, listItemSpecs, "A->B", fnRender)).IsFail():
			if view3DResult.IsAvailable():
				ErrorPrint(res, "Transfer A->B failed.")
			break

		print("A->B complete. Switching to B->A after 2 seconds.")
		CThreadUtilities.Sleep(2000)

		# B -> A 이송 (왕복) # Transfer B -> A (round trip)
		print("Starting transfer B->A.")
		if (res := TransferAllItems(palletB, spacePlanningStaticSPA, palletA, listItemSpecs, "B->A", fnRender)).IsFail():
			if view3DResult.IsAvailable():
				ErrorPrint(res, "Transfer B->A failed.")
			break

		print("Round trip complete.")

		# 3D 뷰가 종료될 때 까지 기다림 # Wait for the 3D view to close
		while view3DResult.IsAvailable():
			CThreadUtilities.Sleep(1)

		break


if __name__ == '__main__':
	main()
