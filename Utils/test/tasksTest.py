import time
import threading
import unittest
import mock
from Utils.classTask import Task


class ConcreteTask(Task):
    def __init__(self, time_sleep=1):
        super(ConcreteTask, self).__init__(name='TestTask', time_sleep=time_sleep)
        self.execute_count = 0

    def execute(self):
        self.execute_count += 1


class TestTaskMethods(unittest.TestCase):
    print "TestTaskMethods" #NOSONAR

    def test_task_is_thread(self):
        print "test_task_is_thread" #NOSONAR
        task = ConcreteTask()
        self.assertIsInstance(task, threading.Thread, msg="test_task_is_thread")

    def test_task_name(self):
        print "test_task_name" #NOSONAR
        task = ConcreteTask()
        self.assertEqual(task.name, 'TestTask', msg="test_task_name")

    def test_task_time_sleep(self):
        print "test_task_time_sleep" #NOSONAR
        task = ConcreteTask()
        self.assertEqual(task._time_sleep, 1, msg="test_task_time_sleep")

    def test_task_execute_is_called(self):
        print "test_task_execute_is_called" #NOSONAR
        task = ConcreteTask(time_sleep=0.05)
        task.daemon = True
        task.start()
        time.sleep(0.2)
        self.assertGreater(task.execute_count, 0, msg="test_task_execute_is_called")

    def test_task_exception_is_handled(self):
        print "test_task_exception_is_handled"  # NOSONAR

        class FailingTask(Task):
            def __init__(self):
                super(FailingTask, self).__init__(name='FailingTask', time_sleep=0.05)
                self._stop_event = threading.Event()

            def execute(self):
                if self._stop_event.is_set():
                    time.sleep(999)
                raise Exception("forced error") #NOSONAR

        with mock.patch('Utils.classTask.log') as mock_log:
            task = FailingTask()
            task.daemon = True
            task.start()
            time.sleep(0.2)
            self.assertTrue(task.is_alive(), msg="test_task_exception_is_handled")
            self.assertTrue(mock_log.error.called, msg="test_task_exception_is_handled")
            task._stop_event.set()