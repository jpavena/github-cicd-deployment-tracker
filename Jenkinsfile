pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 10, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    parameters {
        booleanParam(name: 'VERIFY_FAILURE', defaultValue: false,
            description: 'Deliberately fail after tests to verify the Webex failure notification. Leave unchecked for normal builds.')
    }

    environment {
        TRACKER_REPOSITORY = 'jpavena/github-cicd-deployment-tracker'
    }

    triggers {
        githubPush()
        // Recover the latest unbuilt revision if the development relay misses an event.
        pollSCM('H/2 * * * *')
    }

    stages {
        stage('Checkout') {
            steps {
                script {
                    env.NOTIFICATION_COMMIT = ''
                    deleteDir()
                    def revision = checkout scm
                    env.NOTIFICATION_COMMIT = revision.GIT_COMMIT
                }
            }
        }

        stage('Python environment') {
            steps {
                script {
                    if (isUnix()) {
                        sh 'python3 -m venv .venv'
                    } else {
                        bat 'python -m venv .venv'
                    }
                }
            }
        }

        stage('Install dependencies') {
            steps {
                script {
                    if (isUnix()) {
                        sh '.venv/bin/python -m pip install --disable-pip-version-check -r requirements-ci.txt'
                    } else {
                        bat '.venv\\Scripts\\python.exe -m pip install --disable-pip-version-check -r requirements-ci.txt'
                    }
                }
            }
        }

        stage('Unit tests') {
            steps {
                script {
                    if (isUnix()) {
                        sh '.venv/bin/python -m xmlrunner discover -s tests -o reports -v'
                    } else {
                        bat '.venv\\Scripts\\python.exe -m xmlrunner discover -s tests -o reports -v'
                    }
                }
            }
            post {
                always {
                    junit testResults: 'reports/TEST-*.xml', allowEmptyResults: false, skipPublishingChecks: true
                }
            }
        }

        stage('Verify failure notification') {
            when {
                expression { params.VERIFY_FAILURE }
            }
            steps {
                error('Intentional Phase 6 verification failure: VERIFY_FAILURE is enabled.')
            }
        }
    }

    post {
        always {
            script {
                def buildStatus = currentBuild.currentResult
                if (!(buildStatus in ['SUCCESS', 'FAILURE'])) {
                    echo "Webex notification skipped: unsupported build result ${buildStatus}."
                } else if (!env.NOTIFICATION_COMMIT || !fileExists('scripts/notify_webex.py')) {
                    echo 'Webex notification unavailable: checkout did not provide the sender and a verified commit.'
                } else {
                    // Keep an existing FAILURE; make a delivery problem visible on a successful build.
                    catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE', catchInterruptions: false,
                               message: 'Webex delivery failed. Check the space before retrying.') {
                        timeout(time: 1, unit: 'MINUTES') {
                            withCredentials([
                                string(credentialsId: 'webex-bot-token', variable: 'WEBEX_ACCESS_TOKEN'),
                                string(credentialsId: 'webex-room-id', variable: 'WEBEX_ROOM_ID')
                            ]) {
                                withEnv(["NOTIFICATION_STATUS=${buildStatus}"]) {
                                    // The sender uses only the standard library, even if venv setup failed.
                                    if (isUnix()) {
                                        sh '''
                                            set +x
                                            python3 -m scripts.notify_webex --repository "$TRACKER_REPOSITORY" --commit "$NOTIFICATION_COMMIT" --build-number "$BUILD_NUMBER" --status "$NOTIFICATION_STATUS" --build-url "$BUILD_URL"
                                        '''
                                    } else {
                                        bat '''
                                            @echo off
                                            python -m scripts.notify_webex --repository "%TRACKER_REPOSITORY%" --commit "%NOTIFICATION_COMMIT%" --build-number "%BUILD_NUMBER%" --status "%NOTIFICATION_STATUS%" --build-url "%BUILD_URL%"
                                        '''
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
