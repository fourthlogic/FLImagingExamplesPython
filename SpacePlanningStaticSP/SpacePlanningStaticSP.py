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


# 메인 함수 # Main function
def main():
	# 3D 뷰 선언 # Declare 3D views
	arrView3DResults = [CGUIView3D() for _ in range(3)]

	res = CResult(EResult.UnknownError)

	while True:
		# 알고리즘 객체 선언 # Declare algorithm object
		spacePlanningStaticSP = CSpacePlanningStaticSP()

		# 팔레트 모서리의 월드 좌표와 적재 높이 설정 # Set world calibration points and stackable height
		if (res := spacePlanningStaticSP.SetCalibrationPoint(SP.ECalibrationCorner.LeftNear, CFLPoint3[Single](100.0, 200.0, 0.0))).IsFail() or \
		   (res := spacePlanningStaticSP.SetCalibrationPoint(SP.ECalibrationCorner.RightNear, CFLPoint3[Single](108.0, 200.0, 0.0))).IsFail() or \
		   (res := spacePlanningStaticSP.SetCalibrationPoint(SP.ECalibrationCorner.RightFar, CFLPoint3[Single](108.0, 208.0, 0.0))).IsFail() or \
		   (res := spacePlanningStaticSP.SetPalletHeight(6.0)).IsFail():
			ErrorPrint(res, "Failed to configure pallet.")
			break

		# 중앙 흡착 그리퍼: 폭·깊이·높이 1.5, 1.5, 1.0, pivot 위 밑면 간격 0.5.
		# Centered suction gripper: width/depth/height 1.5, 1.5, 1.0; bottom offset 0.5 above the pivot.
		# 팔레트·아이템과 같은 단위이며 실제 그리퍼 치수에 맞춰 설정합니다.
		# Use the same units as the pallet/items and adjust these values to the actual gripper.
		if (res := spacePlanningStaticSP.SetApproachClearanceBox(1.5, 1.5, 1.0, 0.5)).IsFail():
			break

		# Item spec 설정 (수평 회전 허용) # Set item specs (horizontal rotation allowed)
		itemSpec1 = SP.SItemSpec(3.0, 4.0, 3.0)
		itemSpec2 = SP.SItemSpec(4.0, 3.0, 3.0)
		itemSpec3 = SP.SItemSpec(5.0, 2.0, 3.0)

		if (res := spacePlanningStaticSP.AddItemSpec(itemSpec1)).IsFail() or \
		   (res := spacePlanningStaticSP.AddItemSpec(itemSpec2)).IsFail() or \
		   (res := spacePlanningStaticSP.AddItemSpec(itemSpec3)).IsFail():
			ErrorPrint(res, "Failed to add item spec.")
			break

		# Static list 파라미터 설정 # Set the static list parameters
		itemCounts = List[Int32]()
		itemCounts.Add(4)
		itemCounts.Add(3)
		itemCounts.Add(2)
		parameters = SP.SStaticListParameters(itemCounts)

		if (res := spacePlanningStaticSP.SetStaticListParameters(parameters)).IsFail():
			ErrorPrint(res, "Failed to set static list parameters.")
			break

		# 같은 item 수량을 직접 순서, 순서 무관, seed shuffle의 세 방식으로 평가
		# Evaluate the same item counts as a direct sequence, order-free supply, and seeded shuffle
		sequenceA = List[Int32]()
		for i32ItemIndex in [0, 1, 2, 0, 1, 2, 0, 1, 0]:
			sequenceA.Add(i32ItemIndex)

		evaluationCaseA = SP.CScoreEvaluationCaseSequenceSP(sequenceA, 1)
		evaluationCaseB = SP.CScoreEvaluationCaseOrderFreeSP(itemCounts)
		evaluationCaseC = SP.CScoreEvaluationCaseShuffledSP(itemCounts, 2, 20260729)

		if (res := spacePlanningStaticSP.AddScoreEvaluationCase(evaluationCaseA, "Alternating sequence")).IsFail() or \
		   (res := spacePlanningStaticSP.AddScoreEvaluationCase(evaluationCaseB, "Order-free counts")).IsFail() or \
		   (res := spacePlanningStaticSP.AddScoreEvaluationCase(evaluationCaseC, "Seeded shuffle")).IsFail() or \
		   (res := spacePlanningStaticSP.EnableImmediateScoreEvaluation(False)).IsFail():
			ErrorPrint(res, "Failed to configure score-evaluation cases.")
			break

		print("Learning...")

		# Learn은 전략을 준비하고, EvaluateScore mode의 Execute가 같은 case들을 평가
		# Learn prepares strategies; Execute in EvaluateScore mode evaluates the same cases
		if (res := spacePlanningStaticSP.Learn()).IsFail():
			ErrorPrint(res, "Failed to learn.")
			break

		if (res := spacePlanningStaticSP.SetExecutionMode(SP.EExecutionMode.EvaluateScore)).IsFail() or \
		   (res := spacePlanningStaticSP.Execute()).IsFail():
			ErrorPrint(res, "Failed to evaluate scores.")
			break

		if not spacePlanningStaticSP.HasValidScoreEvaluation():
			ErrorPrint(CResult(EResult.NoResult), "Score evaluation did not commit results.")
			break

		# 한 고정 strategy에 대해 case별 요약과 실제 배치 순서를 보관
		# Keep each case summary and actual placement order for one fixed strategy
		evaluationStrategyId = SP.SSpacePlanningStrategyId(SP.EStrategyGroup.Search, 0)
		i32EvaluationCaseCount = spacePlanningStaticSP.GetScoreEvaluationCaseCount()
		if i32EvaluationCaseCount != 3:
			ErrorPrint(CResult(EResult.NoResult), "Expected three committed score-evaluation cases.")
			break

		arrCaseInfos = [SP.SScoreEvaluationCaseInfo() for _ in range(3)]
		arrEvaluationResults = [SP.SScoreEvaluationResult() for _ in range(3)]
		bResultFailed = False

		for i in range(i32EvaluationCaseCount):
			res, arrCaseInfos[i] = spacePlanningStaticSP.GetScoreEvaluationCaseInfo(i, arrCaseInfos[i])
			if res.IsFail():
				ErrorPrint(res, "Failed to get score-evaluation results.")
				bResultFailed = True
				break

			res, arrEvaluationResults[i] = spacePlanningStaticSP.GetScoreEvaluationResult(
				evaluationStrategyId,
				arrCaseInfos[i].u64CaseId,
				arrEvaluationResults[i]
			)
			if res.IsFail():
				ErrorPrint(res, "Failed to get score-evaluation results.")
				bResultFailed = True
				break

			print(
				f"Case {chr(ord('A') + i)} - {arrCaseInfos[i].strName}: placed "
				f"{arrEvaluationResults[i].i32PlacedItemCount}/{arrCaseInfos[i].i32TotalItemCount}, "
				f"utilization {arrEvaluationResults[i].f64VolumeUtilization * 100.0:.2f}%"
			)

		if bResultFailed:
			break

		arrFlogItems = [CFL3DObjectGroup() for _ in range(3)]
		bReplayFailed = False
		# Online 전략의 별도 객체에 평가 배치를 재현 # Replay evaluated placements with an Online strategy, without learned planner constraints
		for i in range(i32EvaluationCaseCount):
			replay = CSpacePlanningStaticSP()
			if (res := replay.Assign(spacePlanningStaticSP)).IsFail() or \
			   (res := replay.SelectStrategy(SP.SSpacePlanningStrategyId(SP.EStrategyGroup.Online, 0))).IsFail() or \
			   (res := replay.SetExecutionMode(SP.EExecutionMode.Interactive)).IsFail() or \
			   (res := replay.ClearInteractiveStates()).IsFail() or \
			   (res := replay.Execute()).IsFail():
				bReplayFailed = True
				break

			for placement in arrEvaluationResults[i].lstPlacements:
				if (res := replay.PushItem(placement.i32ItemIndex)).IsFail() or \
				   (res := replay.AddPlacement(placement)).IsFail():
					bReplayFailed = True
					break

			if bReplayFailed:
				break

			res, arrFlogItems[i] = replay.Get3DObject(arrFlogItems[i])
			if res.IsFail():
				bReplayFailed = True
				break

		if bReplayFailed:
			ErrorPrint(res, "Failed to replay score-evaluation placements.")
			break

		i32ViewWidth = 600
		i32ViewHeight = 500
		i32PalletIndex = spacePlanningStaticSP.GetItemSpecCount()

		bPushFailed = False
		for i in range(i32EvaluationCaseCount):
			view3DResult = arrView3DResults[i]
			info = arrCaseInfos[i]
			evaluationResult = arrEvaluationResults[i]

			if (res := view3DResult.Create(i32ViewWidth * i, 0, i32ViewWidth * (i + 1), i32ViewHeight)).IsFail():
				ErrorPrint(res, "Failed to create a 3D view.")
				bPushFailed = True
				break

			view3DResult.SetRenderingTransparencyMode(ERenderingTransparencyMode.DepthPeelingOIT)
			view3DResult.SetRenderingResolutionScale(2)

			# 결과 뷰에 해당 case의 world-space 오브젝트 추가
			# Push this case's world-space objects to its result view
			for j in range(arrFlogItems[i].GetObjectCount()):
				res, i32ObjIndex = view3DResult.PushObject(arrFlogItems[i].GetObjectByIndex(j), -1)
				if res.IsFail():
					ErrorPrint(res, "Failed to push 3D object.")
					bPushFailed = True
					break

				objView3D = view3DResult.GetView3DObject(i32ObjIndex)
				if objView3D is not None:
					objView3D.SetOpacity(0.15 if j == i32PalletIndex else 0.6)

			if bPushFailed:
				break

			# 화면에 출력하기 위해 3D 뷰에서 레이어 0번을 얻어옴 # Obtain layer 0 from the 3D view for display
			# 이 객체는 뷰에 속해있기 때문에 따로 해제할 필요가 없음 # This object belongs to the view and does not need to be released separately
			layer3DResult = view3DResult.GetLayer(0)
			layer3DResult.DrawTextCanvas(
				CFLPoint[Double](0, 0),
				f"Case {chr(ord('A') + i)} - {info.strName}",
				EColor.YELLOW,
				EColor.BLACK,
				20
			)

			# 결과 정보를 3D 뷰에 텍스트로 표시 # Draw result summary text on the 3D view
			strResultInfo = (
				f"Evaluation strategy: group={evaluationStrategyId.eGroup}, id={evaluationStrategyId.i32IDInStrategy}\n"
				f"Placed items: {evaluationResult.i32PlacedItemCount}/{info.i32TotalItemCount}\n"
				f"Volume utilization: {evaluationResult.f64VolumeUtilization * 100.0:.1f}%\n"
				f"World coordinates: top-face pivot"
			)
			layer3DResult.DrawTextCanvas(CFLPoint[Double](0, 25), strResultInfo, EColor.YELLOW, EColor.BLACK, 16)

			view3DResult.ZoomFit()
			view3DResult.Invalidate(True)

		if bPushFailed:
			break

		bSynchronizeFailed = False
		for i in range(1, i32EvaluationCaseCount):
			if (res := arrView3DResults[0].SynchronizePointOfView(arrView3DResults[i])[0]).IsFail():
				ErrorPrint(res, "Failed to synchronize 3D view points.")
				bSynchronizeFailed = True
				break

			if (res := arrView3DResults[0].SynchronizeWindow(arrView3DResults[i])[0]).IsFail():
				ErrorPrint(res, "Failed to synchronize 3D view windows.")
				bSynchronizeFailed = True
				break

		if bSynchronizeFailed:
			break

		# 3D 뷰 중 하나가 종료될 때까지 기다림 # Wait until any of the three 3D views is closed
		while arrView3DResults[0].IsAvailable() and \
			  arrView3DResults[1].IsAvailable() and \
			  arrView3DResults[2].IsAvailable():
			CThreadUtilities.Sleep(1)

		break


if __name__ == '__main__':
	main()
