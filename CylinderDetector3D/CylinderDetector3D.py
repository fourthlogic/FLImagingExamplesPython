# FLImagingClrPy 선언 # Declare FLImagingClrPy
from FLImagingClrPy import *

# You must call the following function once
# before using any features of the FLImaging(R) library
CLibraryUtilities.Initialize()

from System.Collections.Generic import List


# 메인 함수 # Main function
def main():

	# 3D 객체 선언 # Declare 3D object
	floSrcObject = CFL3DObject()

	# 뷰 선언 # Declare view
	view3DSrc = CGUIView3D()
	view3DResult = CGUIView3D()

	res = CResult(EResult.UnknownError)

	while True:
		# 원본 점군 로드 # Load the source point cloud
		if((res := floSrcObject.Load("../../ExampleImages/CylinderDetector3D/bins.fl3do")).IsFail()):
			ErrorPrint(res, "Failed to load ../../ExampleImages/CylinderDetector3D/bins.fl3do.\n")
			break

		# 뷰 생성 # Create view
		if((res := view3DSrc.Create(0, 0, 640, 640)).IsFail() or
		   (res := view3DResult.Create(640, 0, 1280, 640)).IsFail()):
			ErrorPrint(res, "Failed to create the source and result 3D views.\n")
			break

		# 원본 장면을 두 뷰에 표시 # Display the source scene on both views
		if((res := view3DSrc.PushObject(floSrcObject)).IsFail() or
		   (res := view3DResult.PushObject(floSrcObject)).IsFail()):
			ErrorPrint(res, "Failed to display the source point cloud on the 3D views.\n")
			break

		# 알고리즘 객체 생성 # Create algorithm object
		cylinderDetector3D = CCylinderDetector3D()

		# 검출할 실린더의 반지름 범위와 최대 개수를 설정 # Set the radius range and maximum count of cylinders to detect
		# 작은 실린더의 관측 점도 포함하도록 최소 inlier 개수를 설정
		# Set the minimum inlier count to include the observed points of the small cylinder
		# 법선 유사도, 최소 표면 Coverage 및 정렬 기준을 설정
		# Set the normal similarity, minimum surface coverage and sort criterion
		if((res := cylinderDetector3D.SetSourceObject(floSrcObject)[0]).IsFail() or
		   (res := cylinderDetector3D.SetMaxCount(9)).IsFail() or
		   (res := cylinderDetector3D.SetMinimumInlierCount(40)).IsFail() or
		   (res := cylinderDetector3D.EnableInlierCountFilter(True)).IsFail() or
		   (res := cylinderDetector3D.EnableSurfaceCoverageFilter(True)).IsFail() or
		   (res := cylinderDetector3D.SetMinimumInlierCount(40)).IsFail() or
		   (res := cylinderDetector3D.SetFitCosineSimilarity(0.98)).IsFail() or
		   (res := cylinderDetector3D.SetMinimumSurfaceCoverage(0.25)).IsFail() or
		   (res := cylinderDetector3D.SetScoreItem(CCylinderDetector3D.EScoreItem.SurfaceCoverage, ESortOrder.Descending)).IsFail()):
			ErrorPrint(res, "Failed to set the Cylinder Detector 3D source object or detection parameters.\n")
			break

		# 알고리즘 수행 # Execute the algorithm
		if((res := cylinderDetector3D.Execute()).IsFail()):
			ErrorPrint(res, "Failed to execute Cylinder Detector 3D.\n")
			break

		# 결과 개수, inlier 개수 및 표면 Coverage 가져오기
		# Get the result count, inlier counts and surface coverages
		i64CylinderCount = cylinderDetector3D.GetResultCount()
		listInlierCounts = List[Int64]()
		listSurfaceCoverages = List[Single]()

		if((res := cylinderDetector3D.GetResultInlierCounts(listInlierCounts)[0]).IsFail() or
		   (res := cylinderDetector3D.GetResultSurfaceCoverages(listSurfaceCoverages)[0]).IsFail()):
			ErrorPrint(res, "Failed to retrieve the result inlier counts or surface coverages.\n")
			break

		# 화면에 출력하기 위해 3D View에서 레이어 0번을 얻어옴 # Obtain layer 0 number from 3D view for display
		# 이 객체는 3D 뷰에 속해있기 때문에 따로 해제할 필요가 없음 # This object belongs to a 3D view and does not need to be released separately
		layer3DSrc = view3DSrc.GetLayer(0)
		layer3DResult = view3DResult.GetLayer(0)
		strCount = "Cylinder Count {0:d}".format(i64CylinderCount)

		if((res := layer3DSrc.DrawTextCanvas(CFLPoint[Double](0, 0), "Source Object", EColor.YELLOW, EColor.BLACK, 20)).IsFail() or
		   (res := layer3DResult.DrawTextCanvas(CFLPoint[Double](0, 0), "Cylinder Detection Result", EColor.YELLOW, EColor.BLACK, 20)).IsFail() or
		   (res := layer3DResult.DrawTextCanvas(CFLPoint[Double](0, 30), strCount, EColor.YELLOW, EColor.BLACK, 12)).IsFail()):
			ErrorPrint(res, "Failed to draw the view titles or cylinder count.\n")
			break

		print("Cylinder Count: {0:d}".format(i64CylinderCount))

		for i in range(i64CylinderCount):
			# 결과 실린더를 3D 객체로 표시 # Display the result cylinder as a 3D object
			flcy = CFLCylinder3[Double]()
			flo = CFL3DObject()

			if((res := cylinderDetector3D.GetResultCylinder(flcy, i)[0]).IsFail() or
			   (res := cylinderDetector3D.GetResultCylinder(flo, i)[0]).IsFail() or
			   (res := (pushResult := view3DResult.PushObject(flo, 0))[0]).IsFail()):
				ErrorPrint(res, "Failed to retrieve a result cylinder or display it as a 3D ROI.\n")
				break

			idx = pushResult[1]
			view3DResult.GetView3DObject(idx).SetOpacity(0.75)

			flpCenter = flcy.GetCenter3D()
			tpCenter = TPoint3[Double](flpCenter.x, flpCenter.y, flpCenter.z)
			# 실린더 중심에는 번호를, 화면 상단에는 상세 결과를 표시
			# Display the index at the cylinder center and the detailed results at the top of the view
			strText = "[{0:d}]".format(i)

			if((res := layer3DResult.DrawText3D(tpCenter, strText, EColor.YELLOW, EColor.BLACK, 12)).IsFail()):
				ErrorPrint(res, "Failed to draw the result cylinder index in 3D.\n")
				break

			strText = "[{0:d}]  Radius: {1:.3f}  Height: {2:.3f}  Inliers: {3:d}  Coverage: {4:.1f}%".format(
				i, flcy.flcBase.GetRadius(), flcy.GetHeight(), listInlierCounts[i], listSurfaceCoverages[i] * 100.0)

			if((res := layer3DResult.DrawTextCanvas(CFLPoint[Double](0, 50 + 18 * i), strText, EColor.YELLOW, EColor.BLACK, 11)).IsFail()):
				ErrorPrint(res, "Failed to draw the result cylinder radius, inlier count and coverage.\n")
				break

			print("[{0:d}] Center: ({1:.3f}, {2:.3f}, {3:.3f}), Radius: {4:.3f}, Height: {5:.3f}, Inliers: {6:d}, Coverage: {7:.1f}%".format(
				i, tpCenter.x, tpCenter.y, tpCenter.z, flcy.flcBase.GetRadius(), flcy.GetHeight(), listInlierCounts[i], listSurfaceCoverages[i] * 100.0))

		if(res.IsFail()):
			break

		if((res := view3DSrc.ZoomFit()).IsFail()):
			ErrorPrint(res, "Failed to set the source camera viewpoint or fit the source scene.\n")
			break

		# 결과 뷰는 원본 뷰와 동일한 시점으로 표시 # Display the result view from the same viewpoint as the source view
		if((res := view3DSrc.SynchronizePointOfView(view3DResult)[0]).IsFail()):
			ErrorPrint(res, "Failed to copy and synchronize the source and result camera viewpoints.\n")
			break

		# 뷰 갱신 # Update view
		view3DSrc.Invalidate(True)
		view3DResult.UpdateObject(-1)
		view3DResult.Invalidate(True)

		# 뷰가 종료될 때까지 기다림 # Wait for the views to close
		while(view3DSrc.IsAvailable() and view3DResult.IsAvailable()):
			CThreadUtilities.Sleep(1)

		view3DSrc.Destroy()
		view3DResult.Destroy()

		break

	# End of main function

# 에러 출력 함수 # Error printing function
def ErrorPrint(res, str):
	if len(str) > 1:
		print(str)

	print(f'Error code : {res.GetResultCode()}\nError name : {res.GetString()}\n')


if __name__ == '__main__':
    main()