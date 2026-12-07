# FLImagingClrPy 선언 # Declare FLImagingClrPy
from FLImagingClrPy import *
import FLImagingCLR.ThreeDim.SpacePlanning as SP

import random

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
	# 3D 뷰 선언 # Declare 3D view
	view3DResult = CGUIView3D()

	res = CResult(EResult.UnknownError)

	while True:
		# 알고리즘 객체 선언 # Declare algorithm object
		spacePlanningDynamicSP = CSpacePlanningDynamicSP()

		# 팔레트 모서리의 월드 좌표와 적재 높이 설정 # Set world calibration points and stackable height
		if (res := spacePlanningDynamicSP.SetCalibrationPoint(SP.ECalibrationCorner.LeftNear, CFLPoint3[Single](100.0, 200.0, 0.0))).IsFail() or \
		   (res := spacePlanningDynamicSP.SetCalibrationPoint(SP.ECalibrationCorner.RightNear, CFLPoint3[Single](112.0, 200.0, 0.0))).IsFail() or \
		   (res := spacePlanningDynamicSP.SetCalibrationPoint(SP.ECalibrationCorner.RightFar, CFLPoint3[Single](112.0, 210.0, 0.0))).IsFail() or \
		   (res := spacePlanningDynamicSP.SetPalletHeight(9.0)).IsFail():
			ErrorPrint(res, "Failed to configure pallet.")
			break

		# 중앙 흡착 그리퍼: 폭·깊이·높이 1.5, 1.5, 1.0, pivot 위 밑면 간격 0.5.
		# Centered suction gripper: width/depth/height 1.5, 1.5, 1.0; bottom offset 0.5 above the pivot.
		# 팔레트·아이템과 같은 단위이며 실제 그리퍼 치수에 맞춰 설정합니다.
		# Use the same units as the pallet/items and adjust these values to the actual gripper.
		if (res := spacePlanningDynamicSP.SetApproachClearanceBox(1.5, 1.5, 1.0, 0.5)).IsFail():
			break

		# Item spec 설정 (수평 회전 허용) # Set item specs (horizontal rotation allowed)
		itemSpec1 = SP.SItemSpec(3.0, 4.0, 3.0)
		itemSpec2 = SP.SItemSpec(4.0, 3.0, 3.0)
		itemSpec3 = SP.SItemSpec(5.0, 2.0, 3.0)

		if (res := spacePlanningDynamicSP.AddItemSpec(itemSpec1)).IsFail() or \
		   (res := spacePlanningDynamicSP.AddItemSpec(itemSpec2)).IsFail() or \
		   (res := spacePlanningDynamicSP.AddItemSpec(itemSpec3)).IsFail():
			ErrorPrint(res, "Failed to add item spec.")
			break

		# Random sequence 파라미터 설정 # Set the random sequence parameters
		# itemChances: 각 아이템 타입의 상대적 출현 비율 # Relative appearance ratio of each item type
		# Lookahead: 다음 배치 결정 시 고려할 선택지 수 # Number of candidates to consider for next placement
		itemChances = List[Single]()
		itemChances.Add(4.0)
		itemChances.Add(3.0)
		itemChances.Add(2.0)
		parameters = SP.SRandomSequenceParameters.CreateInfinite(itemChances, 1)

		if (res := spacePlanningDynamicSP.SetRandomSequenceParameters(parameters)).IsFail():
			ErrorPrint(res, "Failed to set random sequence parameters.")
			break

		spacePlanningDynamicSP.EnableFallbackPolicy(True)

		# 전략 준비와 score evaluation을 분리 # Separate strategy preparation from score evaluation
		if (res := spacePlanningDynamicSP.EnableImmediateScoreEvaluation(False)).IsFail() or \
		   (res := spacePlanningDynamicSP.Learn()).IsFail():
			ErrorPrint(res, "Failed to learn.")
			break

		if (res := spacePlanningDynamicSP.SetExecutionMode(SP.EExecutionMode.EvaluateScore)).IsFail() or \
		   (res := spacePlanningDynamicSP.Execute()).IsFail():
			ErrorPrint(res, "Failed to evaluate scores.")
			break

		if not spacePlanningDynamicSP.HasValidOptimalStrategy():
			ErrorPrint(CResult(EResult.NoResult), "Score evaluation did not produce an optimal strategy.")
			break

		# 학습된 전략 중 최적 전략 선택 # Select the optimal strategy among learned strategies
		optimalStrategyId = spacePlanningDynamicSP.GetOptimalStrategyId()

		if (res := spacePlanningDynamicSP.SelectStrategy(optimalStrategyId)).IsFail():
			ErrorPrint(res, "Failed to select strategy.")
			break

		print(f"Optimal strategy: group={optimalStrategyId.eGroup}, id={optimalStrategyId.i32IDInStrategy}")

		# 3D 뷰 생성 # Create 3D view
		if (res := view3DResult.Create(600, 0, 1200, 600)).IsFail():
			ErrorPrint(res, "Failed to create the 3D view.")
			break

		view3DResult.SetRenderingTransparencyMode(ERenderingTransparencyMode.DepthPeelingOIT)
		view3DResult.SetRenderingResolutionScale(2)

		i32ItemCount = spacePlanningDynamicSP.GetItemSpecCount()

		# 타이틀은 layer 0에 한 번만 그림 # Draw title once on layer 0
		# 매 스텝마다 갱신되는 상태 텍스트는 layer 1을 Clear 후 재작성 # Per-step status goes on layer 1, cleared each step
		view3DResult.GetLayer(0).DrawTextCanvas(CFLPoint[Double](0, 0), "Dynamic SP - Interactive Placement", EColor.YELLOW, EColor.BLACK, 20)

		# 인터랙티브 모드 실행 # Run in interactive mode
		if (res := spacePlanningDynamicSP.SetExecutionMode(SP.EExecutionMode.Interactive)).IsFail() or \
		   (res := spacePlanningDynamicSP.Execute()).IsFail():
			ErrorPrint(res, "Failed to execute the algorithm.")
			break

		# 아이템 도착 시뮬레이션 (컨베이어 벨트 상황) # Simulate item arrival (conveyor belt scenario)
		# 아이템 타입을 무작위로 생성하여 팔레트가 꽉 찰 때까지 계속 배치
		# Randomly generate item types and keep placing until the pallet is full (EResult.FullOfCapacity)

		i32ArrivalIdx = 0
		i32PlacedCount = 0

		bLoopFailed = False

		while True:
			if not view3DResult.IsAvailable():
				break

			i32ItemType = random.randrange(0, i32ItemCount)

			# 아이템을 대기열에 추가하고 권장 위치에 자동 배치
			# Push item to queue and automatically place it at the recommended position
			placement = None

			res, placement = spacePlanningDynamicSP.PushAndPlace(i32ItemType, True, placement)

			i32ArrivalIdx += 1

			if res.IsFail():
				if res == CResult(EResult.FullOfCapacity):
					# 팔레트가 꽉 참 — 정상 종료 # Pallet is full — normal termination
					print(f"Arrival {i32ArrivalIdx}: pallet is full. Stopping.")
					break
				# 예상치 못한 오류 # Unexpected error
				ErrorPrint(res, "Failed to push and place.")
				bLoopFailed = True
				break

			i32PlacedCount += 1

			# 배치 결과는 윗면 pivot의 월드 좌표 # Placement reports the top-face pivot in world coordinates
			print(
				f"Arrival {i32ArrivalIdx}: item {placement.i32ItemIndex}, rotation={placement.eRotation}, "
				f"world pivot=[{placement.flpPosition.x:.1f}, {placement.flpPosition.y:.1f}, {placement.flpPosition.z:.1f}]"
			)

			flogItems = CFL3DObjectGroup()
			res, flogItems = spacePlanningDynamicSP.Get3DObject(flogItems)
			if res.IsFail():
				ErrorPrint(res, "Failed to build world-space item objects.")
				bLoopFailed = True
				break

			view3DResult.Lock()

			# 매 스텝마다 world-space 오브젝트로 뷰를 재구성
			# Rebuild the view with world-space objects on each step
			view3DResult.ClearObjects()

			for i in range(flogItems.GetObjectCount()):
				res, i32ObjIndex = view3DResult.PushObject(flogItems.GetObjectByIndex(i), -1)
				obj = view3DResult.GetView3DObject(i32ObjIndex)
				if obj is not None:
					obj.SetOpacity(0.15 if i == i32ItemCount else 0.6)

			# 상태 텍스트는 layer 1에 매 스텝 Clear 후 재작성 # Clear layer 1 each step and redraw status text
			# 이 객체는 뷰에 속해있기 때문에 따로 해제할 필요가 없음 # This object belongs to the view and does not need to be released separately
			layer3DStatus = view3DResult.GetLayer(1)
			layer3DStatus.Clear()

			res, f32TotalVolume, f32UsedVolume = spacePlanningDynamicSP.GetCurrentVolumeUsage(0.0, 0.0)
			f32VolumeUsage = 100.0 * f32UsedVolume / f32TotalVolume if f32TotalVolume > 0.0 else 0.0

			strStatus = (
				f"Arrival {i32ArrivalIdx}  |  Placed: {i32PlacedCount}  |  Volume Usage: {f32VolumeUsage:.1f}% ({f32UsedVolume:.1f} / {f32TotalVolume:.1f})\n"
				f"World-space rendering enabled"
			)

			layer3DStatus.DrawTextCanvas(CFLPoint[Double](0, 25), strStatus, EColor.YELLOW, EColor.BLACK, 16)

			# 첫 아이템 배치 시 카메라를 전체에 맞게 조정 # Fit camera to all objects on first placement
			if i32PlacedCount == 1:
				view3DResult.ZoomFit()

			view3DResult.Unlock()

			# 이미지 뷰를 갱신 합니다. # Update image view
			view3DResult.Invalidate(True)

			# 배치 과정을 눈으로 확인할 수 있도록 잠시 대기 # Pause briefly so the placement process is visible
			CThreadUtilities.Sleep(600)

		if bLoopFailed:
			break

		if not view3DResult.IsAvailable():
			break

		# 최종 결과 요약 출력 # Print final result summary
		res, f32TotalVolume, f32UsedVolume = spacePlanningDynamicSP.GetCurrentVolumeUsage(0.0, 0.0)
		f32VolumeUsage = 100.0 * f32UsedVolume / f32TotalVolume if f32TotalVolume > 0.0 else 0.0

		layer3DStatus = view3DResult.GetLayer(1)
		layer3DStatus.Clear()

		strFinalInfo = (
			f"Done  |  Arrivals: {i32ArrivalIdx}  |  Placed: {i32PlacedCount}  |  "
			f"Volume Usage: {f32VolumeUsage:.1f}% ({f32UsedVolume:.1f} / {f32TotalVolume:.1f})"
		)

		layer3DStatus.DrawTextCanvas(CFLPoint[Double](0, 25), strFinalInfo, EColor.YELLOW, EColor.BLACK, 16)

		view3DResult.Invalidate(True)

		# 3D 뷰가 종료될 때 까지 기다림 # Wait for the 3D view to close
		while view3DResult.IsAvailable():
			CThreadUtilities.Sleep(1)

		break


if __name__ == '__main__':
	main()
