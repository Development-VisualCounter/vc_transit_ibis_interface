import os
import unittest

from Utils.test.loggerTest import TestLoggerMethods
from Config.test.configTest import TestConfigMethods
from Utils.test.tasksTest import TestTaskMethods
from Utils.test.clockTest import TestClockMethods
from InitService.test.initServiceTest import TestInitServiceMethods
from Corehandler.test.coreHandlerTest import TestCoreHandlerMethods
from Corehandler.test.coreHandlerUnitTest import TestCounts, TestCoreHandlerUnit
from Utils.test.ibisXmlTest import TestIbisXmlMethods
from Utils.test.xsdValidatorTest import TestXsdValidator
from Protocol.test.ibisHttpServerTest import TestDispatcherMethods, TestRequestHandler, TestIbisHttpServer
from Protocol.test.deviceManagementServiceTest import TestDeviceManagementServiceMethods
from Protocol.test.passengerCountingServiceTest import TestCountsByClass, TestPassengerCountingServiceMethods
from Protocol.test.sntpTest import TestSntpMethods, TestServerPoll
from Protocol.test.bgs457Test import TestBgs457Methods
from Protocol.test.gnssTest import TestGnssMethods
from Protocol.test.cisTest import TestCisMethods, TestCisSubscriptionMessages, TestCisOperationalData
from Protocol.test.taskTimeSyncTest import TestTimeSyncTask
from Protocol.test.taskCisTest import TestCisConsumerTask
from Protocol.test.taskGnssTest import TestGnssListenerTask
from Protocol.test.ftpSenderTest import TestSftpSender
from Protocol.test.ibisDiscoveryTest import TestIbisDiscovery
from Protocol.test.taskIbisServerTest import TestIbisServerTask
from Protocol.test.xsdConformanceTest import TestXsdConformance
from Protocol.test.bgs457GoldenTest import TestBgs457MatchesClientExample
from Protocol.test.subscriptionManagerTest import TestSubscriber, TestSubscriptionManager, TestSubscriptionManagerTopics
from Protocol.test.countingStateTrackerTest import TestCountingStateTracker
from Protocol.test.vdvSettingsTest import TestServiceVersions, TestObjectClassMap, TestStartCountingApproach
from WebConfig.test.configWebTest import TestConfigSchema, TestConfigStore, TestConfigAuth, TestConfigWebApp
from Protocol.test.notificationTaskTest import (TestNotificationTaskInterval, TestNotificationTaskIncrement,
                                                 TestNotificationTaskDoorClose, TestNotificationTaskLeavingStop,
                                                 TestNotificationTaskCountingState)


test_classes_to_run = [TestLoggerMethods, TestConfigMethods, TestClockMethods,
                       TestTaskMethods, TestCoreHandlerMethods, TestCounts, TestCoreHandlerUnit,
                       TestInitServiceMethods,
                       TestIbisXmlMethods, TestXsdValidator,
                       TestDispatcherMethods, TestRequestHandler, TestIbisHttpServer,
                       TestDeviceManagementServiceMethods,
                       TestCountsByClass, TestPassengerCountingServiceMethods,
                       TestSntpMethods, TestBgs457Methods, TestGnssMethods, TestCisMethods, TestCisSubscriptionMessages, TestCisOperationalData,
                       TestServerPoll, TestTimeSyncTask, TestCisConsumerTask, TestGnssListenerTask,
                       TestSftpSender, TestIbisDiscovery, TestIbisServerTask,
                       TestXsdConformance, TestBgs457MatchesClientExample,
                       TestSubscriber, TestSubscriptionManager, TestSubscriptionManagerTopics,
                       TestCountingStateTracker,
                       TestNotificationTaskInterval, TestNotificationTaskIncrement,
                       TestNotificationTaskDoorClose, TestNotificationTaskLeavingStop,
                       TestNotificationTaskCountingState,
                       TestConfigSchema, TestConfigStore, TestConfigAuth, TestConfigWebApp,
                       TestServiceVersions, TestObjectClassMap, TestStartCountingApproach]
#test_classes_to_run = [TestClassSendInfoMethods] #NOSONAR


class CapturingTestResult(unittest.TextTestResult):
    def __init__(self, stream, descriptions, verbosity):
        super(CapturingTestResult, self).__init__(stream, descriptions, verbosity)
        self.results = []

    def addSuccess(self, test):
        super(CapturingTestResult, self).addSuccess(test)
        self.results.append((test._testMethodName, 'OK'))

    def addFailure(self, test, err):
        super(CapturingTestResult, self).addFailure(test, err)
        self.results.append((test._testMethodName, 'FAILURE'))

    def addError(self, test, err):
        super(CapturingTestResult, self).addError(test, err)
        self.results.append((test._testMethodName, 'ERROR'))


def run_tests():
    loader = unittest.TestLoader()

    suites_list = []
    for test_class in test_classes_to_run:
        suite = loader.loadTestsFromTestCase(test_class)
        suites_list.append(suite)

    big_suite = unittest.TestSuite(suites_list)

    runner = unittest.TextTestRunner(resultclass=CapturingTestResult, verbosity=2)
    result = runner.run(big_suite)

    print("\nTest: \t\t\t\t\t\t\t\t\t\t  Results:")
    print("-" * 80)
    for test_name, status in result.results:
        print("{:<60} \t\t\t {:<10}".format(test_name, status))

if __name__ == '__main__':
    run_tests()